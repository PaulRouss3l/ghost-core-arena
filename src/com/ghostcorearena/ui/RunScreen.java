package com.ghostcorearena.ui;

import java.awt.Color;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.campaign.CustomUIPanelPlugin;
import com.fs.starfarer.api.campaign.CustomVisualDialogDelegate;
import com.fs.starfarer.api.fleet.FleetMemberAPI;
import com.fs.starfarer.api.fleet.FleetMemberType;
import com.fs.starfarer.api.impl.campaign.ids.Personalities;
import com.fs.starfarer.api.ui.Alignment;
import com.fs.starfarer.api.ui.ButtonAPI;
import com.fs.starfarer.api.ui.CustomPanelAPI;
import com.fs.starfarer.api.ui.CutStyle;
import com.fs.starfarer.api.ui.LabelAPI;
import com.fs.starfarer.api.ui.TooltipMakerAPI;
import com.fs.starfarer.api.ui.TooltipMakerAPI.TooltipCreator;
import com.fs.starfarer.api.ui.TooltipMakerAPI.TooltipLocation;
import com.fs.starfarer.api.util.Misc;
import com.ghostcorearena.rules.Offer;
import com.ghostcorearena.rules.Officer;
import com.ghostcorearena.rules.PoolShip;
import com.ghostcorearena.rules.Rarity;
import com.ghostcorearena.rules.Refusal;
import com.ghostcorearena.rules.RunShip;
import com.ghostcorearena.rules.ShipPool;
import com.ghostcorearena.rules.Shop;
import com.ghostcorearena.rules.StarBonus;
import com.ghostcorearena.run.ArenaRun;
import com.ghostcorearena.run.RunManager;

/**
 * The screen between two fights: the Shop on the left, the fleet and the Bench on the right. Every click acts
 * on the saved Run at once, so closing the screen pauses the Run.
 */
public final class RunScreen implements CustomVisualDialogDelegate {
    public static final float WIDTH = 1000f;
    public static final float HEIGHT = 660f;

    static final Color GOLD = new Color(255, 215, 94);
    private static final Color ROW = new Color(12, 27, 35);
    private static final Color ROW_FROZEN = new Color(18, 54, 76);
    private static final Color MERGE = new Color(42, 33, 6);
    private static final Color BAR = new Color(63, 169, 196);
    private static final Color BAR_BACK = new Color(18, 36, 43);

    private static final float COLUMN = 480f;
    private static final float LEFT = 10f;
    private static final float RIGHT = 510f;
    private static final float TOP = 66f;
    private static final float FOOTER = 40f;
    private static final float COLUMN_HEIGHT = HEIGHT - TOP - FOOTER - 8f;
    private static final float OFFER_HEIGHT = 58f;
    private static final float SHIP_HEIGHT = 48f;
    private static final float ACTIONS_HEIGHT = 28f;
    /** The game insets a button's label by this much. */
    private static final float LABEL_INSET = 8f;
    private static final int POOL_COLUMNS = 6;
    private static final float POOL_ICON = 66f;

    private static final String[][] PERSONALITIES = {
        {Personalities.CAUTIOUS, "Keeps its distance and backs off early."},
        {Personalities.STEADY, "Balances attack and defence."},
        {Personalities.AGGRESSIVE, "Presses the attack and closes in."},
        {Personalities.RECKLESS, "Charges in, whatever the danger."},
    };

    private final ArenaRun run;
    private final Shop shop;
    private final List<String> officerSkills;
    /** What the header says about the network. */
    private final String status;
    private final Runnable onPause;
    private final Runnable onFight;
    private final Map<String, FleetMemberAPI> pictures = new HashMap<>();

    private CustomPanelAPI root;
    private CustomPanelAPI content;
    private DialogCallbacks callbacks;
    private TooltipMakerAPI fleetColumn;
    private int selected;
    /** The left column shows the Run Pool instead of the Offers. */
    private boolean showPool;
    private String message = "";
    /** Rebuild on the next frame: the click that asked for it comes from a panel about to be removed. */
    private boolean dirty;
    private boolean closed;
    private boolean fight;

    private final Backdrop backdrop = new Backdrop(this::press, this::close);

    /** One of {@code onPause} and {@code onFight} runs once the screen is closed. */
    public RunScreen(ArenaRun run, List<String> officerSkills, String status, Runnable onPause, Runnable onFight) {
        this.run = run;
        this.shop = RunManager.shop(run);
        this.officerSkills = officerSkills;
        this.status = status;
        this.onPause = onPause;
        this.onFight = onFight;
    }

    // Clicks

    private void press(String id) {
        if (closed || dirty) return;
        int colon = id.indexOf(':');
        String action = colon < 0 ? id : id.substring(0, colon);
        String argument = colon < 0 ? "" : id.substring(colon + 1);
        message = "";
        dirty = true;
        switch (action) {
            case "close": close(); break;
            case "xp":
                if (shop.whyNotBuyXp() == null) shop.buyXp();
                break;
            case "reroll":
                if (shop.whyNotReroll() == null) shop.reroll();
                break;
            case "cycle":
                if (shop.pendingMerge() == null && run.serverId == null) shop.nextCycle();
                break;
            case "fight":
                if (shop.pendingMerge() != null) break;
                fight = true;
                close();
                break;
            case "pool": showPool = !showPool; break;
            case "officer": chooseOfficer(argument); break;
            case "buy": buy(Integer.parseInt(argument)); break;
            case "freeze": freeze(Integer.parseInt(argument)); break;
            default: pressShip(action, Integer.parseInt(argument)); break;
        }
    }

    private void buy(int slot) {
        if (shop.whyNotBuy(slot) != null) return;
        String hullId = run.shop.offers.get(slot).hullId;
        shop.buy(slot);
        if (shop.pendingMerge() != null) return;
        RunShip bought = run.shop.ships.get(run.shop.ships.size() - 1);
        message = GameNames.hull(hullId) + (bought.active ? " joins the fleet." : " goes to the Bench.");
    }

    private void freeze(int slot) {
        if (shop.whyNotFreeze(slot) == null) shop.setFrozen(slot, !run.shop.offers.get(slot).frozen);
    }

    private void chooseOfficer(String personality) {
        RunShip s = shop.pendingMerge();
        if (s == null) return;
        shop.chooseOfficer(personality, officerSkills);
        message = GameNames.hull(s.hullId) + ": level " + s.officer.level + " officer with "
                + GameNames.skills(s.officer) + ".";
    }

    private void pressShip(String action, int uid) {
        RunShip s = null;
        for (RunShip o : run.shop.ships) if (o.uid == uid) s = o;
        if (s == null) return;
        switch (action) {
            case "select":
                selected = selected == uid ? 0 : uid;
                break;
            case "bench":
                if (shop.whyNotBench(s) == null) shop.toBench(s);
                break;
            case "fleet":
                if (shop.whyNotActivate(s) == null) shop.toFleet(s);
                break;
            case "flagship":
                if (shop.whyNotFlagship(s) == null) shop.setFlagship(s);
                break;
            case "sell":
                if (shop.whyNotSell(s) == null) shop.sell(s);
                break;
            default: break;
        }
    }

    private void close() {
        if (closed) return;
        closed = true;
        callbacks.dismissDialog();
    }

    // Drawing

    @Override
    public void init(CustomPanelAPI panel, DialogCallbacks callbacks) {
        this.root = panel;
        this.callbacks = callbacks;
        rebuild();
    }

    private void rebuild() {
        float scroll = fleetColumn == null || fleetColumn.getExternalScroller() == null ? 0f
                : fleetColumn.getExternalScroller().getYOffset();
        if (content != null) root.removeComponent(content);
        content = root.createCustomPanel(WIDTH, HEIGHT, new Box(this::press));
        header();
        if (shop.pendingMerge() != null) mergeBanner(shop.pendingMerge());
        else if (showPool) runPool();
        else offers();
        fleet(scroll);
        footer();
        root.addComponent(content).inTL(0f, 0f);
    }

    private void header() {
        Color h = Misc.getHighlightColor();
        TooltipMakerAPI ui = content.createUIElement(WIDTH - 20f, TOP - 6f, false);
        ui.addTitle("Ghost Core Arena");
        ui.addPara("Run Cycle %s     Wins %s / " + RunManager.WINS + "     Losses %s / "
                + RunManager.LOSSES + "     Fragments %s     " + status, 6f, h, "" + run.shop.cycle,
                "" + run.wins, "" + run.losses, "" + run.shop.fragments);
        content.addUIElement(ui).inTL(LEFT, 6f);
    }

    private void offers() {
        TooltipMakerAPI ui = content.createUIElement(COLUMN, COLUMN_HEIGHT, false);
        ui.addSectionHeading("Shop", Alignment.MID, 0f);
        int tier = shop.tier();
        boolean last = tier == run.rules.tiers();
        int from = run.rules.xpFor(tier);
        int to = last ? from : run.rules.xpFor(tier + 1);
        if (last) {
            ui.addPara("Shop Tier %s (highest)     Income %s", 8f, Misc.getHighlightColor(), "" + tier,
                    "" + run.rules.income(tier));
        } else {
            ui.addPara("Shop Tier %s     XP %s / " + to + "     Income %s", 8f, Misc.getHighlightColor(), "" + tier,
                    "" + run.shop.xp, "" + run.rules.income(tier));
        }
        float share = last ? 1f : (run.shop.xp - from) / (float) (to - from);
        CustomPanelAPI bar = content.createCustomPanel(COLUMN - 10f, 6f,
                new Box(this::press).fill(BAR_BACK).bar(BAR, share));
        ui.addCustom(bar, 4f);
        ButtonAPI xp = button(ui, "+" + run.rules.xpBought + " XP (" + run.rules.xpCost + ")", "xp", 120f, 8f,
                shop.whyNotBuyXp());
        if (shop.whyNotBuyXp() == null) {
            tooltip(ui, "Shop Tier " + (tier + 1) + ": DP Limit " + run.rules.dpLimit(tier + 1) + ", "
                    + run.rules.income(tier + 1) + " Fragments per Cycle from the next one, and rarer ships.");
        }
        ButtonAPI reroll = button(ui, "Reroll (" + run.rules.rerollCost + ")", "reroll", 120f, 0f,
                shop.whyNotReroll());
        reroll.getPosition().rightOfTop(xp, 8f);
        ButtonAPI pool = button(ui, "Ships of this Run", "pool", 150f, 0f, null);
        pool.getPosition().rightOfTop(reroll, 8f);
        content.addUIElement(ui).inTL(LEFT, TOP);

        float y = TOP + 116f;
        for (int i = 0; i < run.shop.offers.size(); i++) {
            Offer o = run.shop.offers.get(i);
            content.addComponent(o == null ? soldRow() : offerRow(i, o)).inTL(LEFT, y);
            y += OFFER_HEIGHT + 6f;
        }
    }

    /** Every hull this Run's Shop can offer, with today's odds. */
    private void runPool() {
        TooltipMakerAPI ui = content.createUIElement(COLUMN, COLUMN_HEIGHT, true);
        ui.addSectionHeading("Ships of this Run", Alignment.MID, 0f);
        button(ui, "Back to the Shop", "pool", 150f, 8f, null);
        ShipPool pool = RunManager.pool(run);
        for (Rarity r : Rarity.values()) {
            List<FleetMemberAPI> ships = new ArrayList<>();
            for (PoolShip p : pool.of(r)) ships.add(member(p.hullId));
            if (ships.isEmpty()) continue;
            ui.addPara("%s: %s of the Offers", 10f, Misc.getGrayColor(), GameNames.color(r), GameNames.rarity(r),
                    run.rules.odds(shop.tier(), r) + "%");
            int rows = (ships.size() + POOL_COLUMNS - 1) / POOL_COLUMNS;
            ui.addShipList(POOL_COLUMNS, rows, POOL_ICON, Misc.getBasePlayerColor(), ships, 2f);
        }
        content.addUIElement(ui).inTL(LEFT, TOP);
    }

    private CustomPanelAPI soldRow() {
        CustomPanelAPI row = content.createCustomPanel(COLUMN, OFFER_HEIGHT, new Box(this::press).outline(BAR_BACK));
        TooltipMakerAPI ui = row.createUIElement(COLUMN - 70f, OFFER_HEIGHT, false);
        ui.addPara("Sold", Misc.getGrayColor(), 20f);
        row.addUIElement(ui).inTL(62f, 0f);
        return row;
    }

    private CustomPanelAPI offerRow(int slot, Offer o) {
        PoolShip p = shop.info(o.hullId);
        CustomPanelAPI row = content.createCustomPanel(COLUMN, OFFER_HEIGHT, new Box(this::press)
                .fill(o.frozen ? ROW_FROZEN : ROW).strip(GameNames.color(p.rarity)));
        picture(row, p.hullId, OFFER_HEIGHT);

        TooltipMakerAPI ui = row.createUIElement(210f, OFFER_HEIGHT, false);
        ui.addPara(GameNames.hull(p.hullId), Misc.getTextColor(), 4f);
        ui.addPara("%s, " + p.dp + " DP", 2f, Misc.getGrayColor(), GameNames.color(p.rarity),
                GameNames.rarity(p.rarity));
        int copies = shop.copies(p.hullId, 1);
        if (shop.completesMerge(p.hullId)) ui.addPara("Completes a Merge", GOLD, 2f);
        else if (copies > 0) ui.addPara("Owned: " + copies, Misc.getGrayColor(), 2f);
        row.addUIElement(ui).inTL(62f, 0f);

        TooltipMakerAPI actions = row.createUIElement(200f, OFFER_HEIGHT, false);
        ButtonAPI buy = button(actions, "Buy (" + shop.price(o) + ")", "buy:" + slot, 90f, 17f, shop.whyNotBuy(slot));
        ButtonAPI freeze = button(actions, o.frozen ? "Unfreeze" : "Freeze", "freeze:" + slot, 90f, 0f,
                shop.whyNotFreeze(slot));
        freeze.getPosition().rightOfTop(buy, 6f);
        row.addUIElement(actions).inTL(COLUMN - 200f, 0f);
        return row;
    }

    private void mergeBanner(RunShip s) {
        CustomPanelAPI banner = content.createCustomPanel(COLUMN, 300f, new Box(this::press).fill(MERGE).outline(GOLD)
                .stars(s.stars, COLUMN - 60f, 10f));
        TooltipMakerAPI ui = banner.createUIElement(COLUMN - 20f, 290f, false);
        ui.addTitle("Merge: " + GameNames.hull(s.hullId), GOLD);
        ui.addPara("Three copies become one stronger ship: %s hull, armor and flux, %s damage. A level %s officer takes "
                + "command. Choose how they fight:", 8f, GOLD, "+" + StarBonus.toughness(s.stars) + "%",
                "+" + StarBonus.damage(s.stars) + "%", "" + Officer.levelFor(s.stars));
        for (String[] p : PERSONALITIES) {
            ui.addButton(GameNames.personality(p[0]), "officer:" + p[0], 130f, 24f, 12f);
            ui.addPara(p[1], Misc.getGrayColor(), 2f);
        }
        banner.addUIElement(ui).inTL(6f, 6f);
        content.addComponent(banner).inTL(LEFT, TOP);
    }

    private void fleet(float scroll) {
        List<RunShip> active = shop.active();
        List<RunShip> bench = shop.bench();
        TooltipMakerAPI ui = content.createUIElement(COLUMN, COLUMN_HEIGHT, true);
        ui.addSectionHeading("Fleet: " + shop.activeDp() + " / " + shop.dpLimit() + " DP", Alignment.MID, 0f);
        for (RunShip s : active) shipRow(ui, s);
        ui.addSectionHeading("Bench: " + bench.size() + " / " + run.rules.benchSize, Alignment.MID, 12f);
        if (bench.isEmpty()) ui.addPara("Empty", Misc.getGrayColor(), 6f);
        for (RunShip s : bench) shipRow(ui, s);
        content.addUIElement(ui).inTL(RIGHT, TOP);
        if (ui.getExternalScroller() != null) ui.getExternalScroller().setYOffset(scroll);
        fleetColumn = ui;
    }

    private void shipRow(TooltipMakerAPI column, RunShip s) {
        PoolShip p = shop.info(s.hullId);
        boolean open = s.uid == selected && shop.pendingMerge() == null;
        float width = COLUMN - 12f;
        float height = SHIP_HEIGHT + (open ? ACTIONS_HEIGHT : 0f);
        Box box = new Box(this::press).fill(ROW).strip(GameNames.color(p.rarity)).stars(s.stars, width - 54f, 6f);
        CustomPanelAPI row = content.createCustomPanel(width, height, open ? box.outline(GOLD) : box);
        picture(row, s.hullId, SHIP_HEIGHT);

        TooltipMakerAPI ui = row.createUIElement(width - 120f, SHIP_HEIGHT, false);
        ButtonAPI name = ui.addButton(GameNames.hull(s.hullId), "select:" + s.uid, Misc.getBrightPlayerColor(), ROW,
                Alignment.LMID, CutStyle.NONE, width - 130f, 20f, 3f);
        name.setEnabled(shop.pendingMerge() == null);
        name.getPosition().setXAlignOffset(-LABEL_INSET);
        if (s.officer != null) {
            tooltip(ui, "Level " + s.officer.level + " officer: " + GameNames.skills(s.officer) + ".");
        }
        LabelAPI details = ui.addPara(details(s, p), Misc.getGrayColor(), 3f);
        details.setHighlight("Flagship");
        details.getPosition().setXAlignOffset(LABEL_INSET);
        row.addUIElement(ui).inTL(56f, 0f);
        if (open) shipActions(row, s, width);
        column.addCustom(row, 5f);
    }

    private String details(RunShip s, PoolShip p) {
        StringBuilder b = new StringBuilder(p.dp + " DP");
        if (s.uid == run.shop.flagship) b.append(", Flagship");
        if (s.officer != null) b.append(", ").append(GameNames.personality(s.officer.personality));
        int copies = shop.copies(s.hullId, s.stars);
        if (copies > 1 && s.stars < Shop.MAX_STARS) b.append(", ").append(copies).append(" / 3 copies");
        return b.toString();
    }

    private void shipActions(CustomPanelAPI row, RunShip s, float width) {
        TooltipMakerAPI ui = row.createUIElement(width - 10f, ACTIONS_HEIGHT, false);
        ButtonAPI move = s.active ? button(ui, "To Bench", "bench:" + s.uid, 110f, 0f, shop.whyNotBench(s))
                : button(ui, "To fleet", "fleet:" + s.uid, 110f, 0f, shop.whyNotActivate(s));
        ButtonAPI flagship = button(ui, "Flagship", "flagship:" + s.uid, 110f, 0f, shop.whyNotFlagship(s));
        flagship.getPosition().rightOfTop(move, 6f);
        ButtonAPI sell = button(ui, "Sell (+" + shop.sellValue(s) + ")", "sell:" + s.uid, 110f, 0f,
                shop.whyNotSell(s));
        sell.getPosition().rightOfTop(flagship, 6f);
        row.addUIElement(ui).inTL(6f, SHIP_HEIGHT);
    }

    private void footer() {
        TooltipMakerAPI text = content.createUIElement(COLUMN, FOOTER, false);
        text.addPara(message, GOLD, 4f);
        content.addUIElement(text).inTL(LEFT, HEIGHT - FOOTER);

        TooltipMakerAPI ui = content.createUIElement(COLUMN, FOOTER, false);
        ButtonAPI leave = ui.addButton("Pause the Run", "close", 140f, 26f, 2f);
        ButtonAPI fight = button(ui, "Fight", "fight", 140f, 0f,
                shop.pendingMerge() == null ? null : Refusal.MERGE_PENDING);
        fight.getPosition().rightOfTop(leave, 8f);
        // It skips a fight, which the server would not accept.
        if (Global.getSettings().isDevMode() && run.serverId == null) {
            ButtonAPI next = button(ui, "Next Cycle (dev)", "cycle", 150f, 0f,
                    shop.pendingMerge() == null ? null : Refusal.MERGE_PENDING);
            next.getPosition().rightOfTop(fight, 8f);
        }
        content.addUIElement(ui).inTL(RIGHT, HEIGHT - FOOTER);
    }

    /** The ship's picture, with the game's own ship tooltip: weapons, hullmods, stats. */
    private void picture(CustomPanelAPI row, String hullId, float height) {
        float size = height - 6f;
        TooltipMakerAPI ui = row.createUIElement(size, size, false);
        ui.addShipList(1, 1, size, Misc.getBasePlayerColor(), List.of(member(hullId)), 0f);
        row.addUIElement(ui).inTL(4f, 3f);
    }

    private FleetMemberAPI member(String hullId) {
        return pictures.computeIfAbsent(hullId, id -> {
            FleetMemberAPI m = Global.getFactory().createFleetMember(FleetMemberType.SHIP, shop.info(id).variantId);
            m.getRepairTracker().setCR(0.7f);
            return m;
        });
    }

    /** A button that explains itself when it is off. */
    private static ButtonAPI button(TooltipMakerAPI ui, String label, String id, float width, float pad, Refusal why) {
        ButtonAPI b = ui.addButton(label, id, width, 24f, pad);
        b.setEnabled(why == null);
        if (why != null) {
            b.setShowTooltipWhileInactive(true);
            tooltip(ui, GameNames.refusal(why));
        }
        return b;
    }

    private static void tooltip(TooltipMakerAPI ui, String text) {
        ui.addTooltipToPrevious(new TooltipCreator() {
            @Override public boolean isTooltipExpandable(Object param) { return false; }
            @Override public float getTooltipWidth(Object param) { return 300f; }
            @Override public void createTooltip(TooltipMakerAPI tooltip, boolean expanded, Object param) {
                tooltip.addPara(text, 0f);
            }
        }, TooltipLocation.ABOVE);
    }

    // Delegate

    @Override
    public CustomUIPanelPlugin getCustomPanelPlugin() {
        return backdrop;
    }

    @Override
    public float getNoiseAlpha() {
        return 0f;
    }

    @Override
    public void advance(float amount) {
        if (!dirty || closed) return;
        dirty = false;
        rebuild();
    }

    @Override
    public void reportDismissed(int option) {
        (fight ? onFight : onPause).run();
    }
}
