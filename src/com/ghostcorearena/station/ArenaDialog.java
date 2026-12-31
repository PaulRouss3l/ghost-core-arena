package com.ghostcorearena.station;

import java.util.List;
import java.util.Map;

import org.lwjgl.input.Keyboard;

import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.combat.EngagementResultAPI;
import com.fs.starfarer.api.util.Misc;
import com.ghostcorearena.run.ArenaRun;
import com.ghostcorearena.run.GameHulls;
import com.ghostcorearena.run.RunManager;
import com.ghostcorearena.ui.GameNames;
import com.ghostcorearena.ui.RunScreen;

/** The station's dialog: start a Run, resume it, abandon it. */
public final class ArenaDialog implements InteractionDialogPlugin {
    private static final int FACTIONS_PER_PAGE = 7;

    private enum Opt { BEGIN, NEXT_PAGE, BACK, SHOP, ABANDON, ABANDON_CONFIRM, LEAVE }

    private InteractionDialogAPI dialog;
    private TextPanelAPI text;
    private OptionPanelAPI options;
    private List<FactionAPI> factions;
    private int page;

    @Override
    public void init(InteractionDialogAPI dialog) {
        this.dialog = dialog;
        this.text = dialog.getTextPanel();
        this.options = dialog.getOptionPanel();
        text.addPara("Rows of dormant consoles light up as you dock. Somewhere below, a Ghost Core replays old battles, "
                + "ship by ship, waiting for someone to fight them.");
        ArenaRun run = RunManager.get();
        if (run != null && !RunManager.repair(run)) {
            text.addPara("The ships of your Run no longer exist in this Sector. The Run is closed.",
                    Misc.getNegativeHighlightColor());
        }
        showMain();
    }

    private void showMain() {
        options.clearOptions();
        ArenaRun run = RunManager.get();
        if (run == null) {
            text.addPara("Your fleet stays docked and untouched during a Run.");
            options.addOption("Begin a Run", Opt.BEGIN);
        } else {
            text.addPara("Run Cycle %s. Wins: %s. Losses: %s.", Misc.getHighlightColor(), "" + run.shop.cycle,
                    "" + run.wins, "" + run.losses);
            options.addOption("Enter the Shop", Opt.SHOP);
            options.addOption("Abandon the Run", Opt.ABANDON);
        }
        options.addOption("Leave", Opt.LEAVE);
        options.setShortcut(Opt.LEAVE, Keyboard.KEY_ESCAPE, false, false, false, true);
    }

    private void showFactions() {
        options.clearOptions();
        if (factions == null) factions = RunManager.startingFactions();
        if (factions.isEmpty()) {
            text.addPara("No faction of this Sector has a ship to lend.", Misc.getNegativeHighlightColor());
        }
        int from = page * FACTIONS_PER_PAGE;
        int to = Math.min(factions.size(), from + FACTIONS_PER_PAGE);
        for (FactionAPI f : factions.subList(from, to)) {
            options.addOption(Misc.ucFirst(f.getDisplayName()), f, f.getBaseUIColor(), null);
        }
        if (factions.size() > FACTIONS_PER_PAGE) options.addOption("More factions", Opt.NEXT_PAGE);
        options.addOption("Back", Opt.BACK);
        options.setShortcut(Opt.BACK, Keyboard.KEY_ESCAPE, false, false, false, true);
    }

    private void begin(FactionAPI faction) {
        ArenaRun run = RunManager.begin(faction);
        text.addPara("%s lends you one ship: %s.", Misc.getHighlightColor(),
                Misc.ucFirst(faction.getDisplayNameWithArticle()), GameNames.hull(run.startingHullId));
        openShop();
    }

    private void openShop() {
        options.clearOptions();
        RunScreen screen = new RunScreen(RunManager.get(), GameHulls.officerSkills(), this::showMain);
        dialog.showCustomVisualDialog(RunScreen.WIDTH, RunScreen.HEIGHT, screen);
    }

    @Override
    public void optionSelected(String optionText, Object data) {
        if (data instanceof FactionAPI) {
            dialog.addOptionSelectedText(data);
            begin((FactionAPI) data);
            return;
        }
        if (!(data instanceof Opt)) return;
        switch ((Opt) data) {
            case BEGIN:
                text.addPara("Which faction do you fly for? It lends you your first ship. The Shop of this Run sells "
                        + "a few of its ships, and a random selection from everyone else.");
                page = 0;
                showFactions();
                break;
            case NEXT_PAGE:
                page = (page + 1) * FACTIONS_PER_PAGE < factions.size() ? page + 1 : 0;
                showFactions();
                break;
            case SHOP:
                openShop();
                break;
            case ABANDON:
                text.addPara("Abandon this Run? Its ships are lost.");
                options.clearOptions();
                options.addOption("Abandon", Opt.ABANDON_CONFIRM);
                options.addOption("Back", Opt.BACK);
                options.setShortcut(Opt.BACK, Keyboard.KEY_ESCAPE, false, false, false, true);
                break;
            case ABANDON_CONFIRM:
                RunManager.end();
                text.addPara("The consoles go dark. The Run is over.");
                showMain();
                break;
            case BACK:
                showMain();
                break;
            case LEAVE:
                dialog.dismiss();
                break;
        }
    }

    @Override public void optionMousedOver(String optionText, Object optionData) {}
    @Override public void advance(float amount) {}
    @Override public void backFromEngagement(EngagementResultAPI battleResult) {}
    @Override public Object getContext() { return null; }
    @Override public Map<String, MemoryAPI> getMemoryMap() { return null; }
}
