package com.ghostcorearena.ui;

import java.awt.Color;
import java.util.List;

import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.campaign.CustomUIPanelPlugin;
import com.fs.starfarer.api.campaign.CustomVisualDialogDelegate;
import com.fs.starfarer.api.fleet.FleetMemberAPI;
import com.fs.starfarer.api.fleet.FleetMemberType;
import com.fs.starfarer.api.ui.Alignment;
import com.fs.starfarer.api.ui.CustomPanelAPI;
import com.fs.starfarer.api.ui.TooltipMakerAPI;
import com.fs.starfarer.api.ui.TooltipMakerAPI.TooltipCreator;
import com.fs.starfarer.api.ui.TooltipMakerAPI.TooltipLocation;
import com.fs.starfarer.api.util.Misc;
import com.ghostcorearena.combat.FightOutcome;
import com.ghostcorearena.net.FightStats;
import com.ghostcorearena.rules.Payout;
import com.ghostcorearena.run.ArenaRun;
import com.ghostcorearena.run.RunManager;

/** Shown after a fight: who won, what is left of both fleets, and where the Run stands. */
public final class ResultScreen implements CustomVisualDialogDelegate {
    public static final float WIDTH = 760f;
    public static final float HEIGHT = 560f;
    private static final float COLUMN = 360f;
    private static final float TOP = 104f;
    private static final float FOOTER = 40f;
    private static final float ROW_HEIGHT = 48f;
    private static final Color ROW = new Color(12, 27, 35);

    private final FightOutcome outcome;
    private final int cycle;
    private final int wins;
    private final int losses;
    private final boolean endless;
    private final Backdrop backdrop = new Backdrop(id -> close(), this::close);
    private DialogCallbacks callbacks;
    private boolean closed;

    /**
     * @param run with this fight already counted
     * @param cycle the Run Cycle of the fight
     */
    public ResultScreen(FightOutcome outcome, ArenaRun run, int cycle) {
        this.outcome = outcome;
        this.cycle = cycle;
        this.wins = run.wins;
        this.losses = run.losses;
        this.endless = run.endless;
    }

    private void close() {
        if (closed) return;
        closed = true;
        callbacks.dismissDialog();
    }

    @Override
    public void init(CustomPanelAPI panel, DialogCallbacks callbacks) {
        this.callbacks = callbacks;
        Color h = Misc.getHighlightColor();
        Color verdict = outcome.won ? Misc.getPositiveHighlightColor() : Misc.getNegativeHighlightColor();

        TooltipMakerAPI top = panel.createUIElement(WIDTH - 20f, TOP - 6f, false);
        top.addTitle(outcome.won ? "Victory" : "Defeat", verdict);
        top.addPara("Run Cycle %s     Wins %s / " + RunManager.WINS + "     Losses %s / " + RunManager.LOSSES, 6f, h,
                "" + cycle, "" + wins, "" + losses);
        if (outcome.stats.timeUp) {
            top.addPara("Time is up: the larger share of its fleet left wins, and a tie is a loss.",
                    Misc.getGrayColor(), 4f);
        }
        if (losses >= RunManager.LOSSES) {
            int credits = Payout.credits(wins);
            top.addPara("Third loss: the Run is over. Reward: %s.", 4f, verdict, h,
                    credits == 0 ? "none" : Misc.getDGSCredits(credits));
        } else if (wins == RunManager.WINS && outcome.won && !endless) {
            top.addPara("Ten victories: the Run is won, and a %s is yours.", 4f, verdict, h, "Ghost Core");
        }
        panel.addUIElement(top).inTL(10f, 6f);

        fleet(panel, "Your fleet", outcome.player, 10f);
        fleet(panel, outcome.opponentName, outcome.opponent, WIDTH - COLUMN - 10f);

        TooltipMakerAPI bottom = panel.createUIElement(160f, FOOTER, false);
        bottom.addButton("Continue", "close", 140f, 26f, 2f);
        panel.addUIElement(bottom).inTL(WIDTH - 160f, HEIGHT - FOOTER);
    }

    private void fleet(CustomPanelAPI panel, String name, FightOutcome.Fleet fleet, float x) {
        TooltipMakerAPI ui = panel.createUIElement(COLUMN, HEIGHT - TOP - FOOTER - 8f, true);
        ui.addSectionHeading(name + ": " + fleet.percent + "% left", Alignment.MID, 0f);
        for (FightOutcome.Ship s : fleet.ships) ship(panel, ui, s);
        if (fleet.unexplained >= 1) {
            ui.addPara("Other damage to the enemy: %s", 8f, Misc.getGrayColor(), Misc.getHighlightColor(),
                    number(fleet.unexplained));
        }
        panel.addUIElement(ui).inTL(x, TOP);
    }

    private static void ship(CustomPanelAPI panel, TooltipMakerAPI column, FightOutcome.Ship s) {
        Color fate = s.stats.lost ? Misc.getNegativeHighlightColor() : Misc.getPositiveHighlightColor();
        CustomPanelAPI row = panel.createCustomPanel(COLUMN - 12f, ROW_HEIGHT,
                new Box(id -> {}).fill(ROW).strip(fate).stars(s.stats.stars, COLUMN - 66f, 6f));
        float size = ROW_HEIGHT - 6f;
        TooltipMakerAPI picture = row.createUIElement(size, size, false);
        picture.addShipList(1, 1, size, Misc.getBasePlayerColor(), List.of(copy(s.member)), 0f);
        row.addUIElement(picture).inTL(4f, 3f);

        TooltipMakerAPI text = row.createUIElement(COLUMN - 80f, ROW_HEIGHT, false);
        text.addPara(s.member.getHullSpec().getHullName() + ", %s", 6f, Misc.getTextColor(), fate,
                s.stats.lost ? "lost" : "survived");
        text.addPara("Dealt %s     Took %s", 3f, Misc.getGrayColor(), Misc.getHighlightColor(),
                number(s.stats.dealt.total()), number(s.stats.taken.total()));
        row.addUIElement(text).inTL(56f, 0f);
        column.addCustom(row, 5f);
        column.addTooltipToPrevious(new DamageTooltip(s.stats), TooltipLocation.BELOW);
    }

    private static String number(double d) {
        return Misc.getWithDGS((float) Math.round(d));
    }

    /** What the damage was made of. */
    private static final class DamageTooltip implements TooltipCreator {
        private final FightStats.Ship ship;

        DamageTooltip(FightStats.Ship ship) {
            this.ship = ship;
        }

        @Override public boolean isTooltipExpandable(Object param) { return false; }
        @Override public float getTooltipWidth(Object param) { return 380f; }

        @Override
        public void createTooltip(TooltipMakerAPI ui, boolean expanded, Object param) {
            line(ui, "Dealt", ship.dealt, 0f);
            line(ui, "Took", ship.taken, 6f);
            ui.addPara("Damage to ships only. Fighters count for their carrier. EMP is not in the total.",
                    Misc.getGrayColor(), 8f);
        }

        private static void line(TooltipMakerAPI ui, String label, FightStats.Damage d, float pad) {
            ui.addPara(label + ": shield %s, armor %s, hull %s, EMP %s", pad, Misc.getHighlightColor(),
                    number(d.shield), number(d.armor), number(d.hull), number(d.emp));
        }
    }

    /** A fresh ship for the picture: the one that fought may be a wreck, and its fleet is gone. */
    private static FleetMemberAPI copy(FleetMemberAPI m) {
        FleetMemberAPI c = Global.getFactory().createFleetMember(FleetMemberType.SHIP, m.getVariant());
        c.getRepairTracker().setCR(0.7f);
        return c;
    }

    @Override public CustomUIPanelPlugin getCustomPanelPlugin() { return backdrop; }
    @Override public float getNoiseAlpha() { return 0f; }
    @Override public void advance(float amount) {}
    @Override public void reportDismissed(int option) {}
}
