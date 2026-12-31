package com.ghostcorearena.station;

import java.util.Map;

import org.lwjgl.input.Keyboard;

import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.combat.EngagementResultAPI;

/** The first menu of the shared station: which mod to open. */
final class StationMenu implements InteractionDialogPlugin {

    private enum Opt { SLAY_THE_SECTOR, ARENA, LEAVE }

    private InteractionDialogAPI dialog;

    @Override
    public void init(InteractionDialogAPI dialog) {
        this.dialog = dialog;
        dialog.getTextPanel().addPara("The Descent Relay takes you in. One deck leads down to the Descent, another to "
                + "the Ghost Core Arena.");
        OptionPanelAPI options = dialog.getOptionPanel();
        options.clearOptions();
        options.addOption("Slay the Sector", Opt.SLAY_THE_SECTOR);
        options.addOption("Ghost Core Arena", Opt.ARENA);
        if (SlayTheSector.isBusy()) {
            String why = "Finish your Slay the Sector Run and recover your fleet first.";
            options.setEnabled(Opt.ARENA, false);
            options.setTooltip(Opt.ARENA, why);
            dialog.getTextPanel().addPara("The Arena is closed to you for now. " + why);
            // No Leave: like Slay the Sector's own dialog, it must not let the Run fleet out into the Sector.
            return;
        }
        options.addOption("Leave", Opt.LEAVE);
        options.setShortcut(Opt.LEAVE, Keyboard.KEY_ESCAPE, false, false, false, true);
    }

    @Override
    public void optionSelected(String optionText, Object data) {
        if (data == Opt.SLAY_THE_SECTOR) open(SlayTheSector.newDialog());
        else if (data == Opt.ARENA) open(new ArenaDialog());
        else if (data == Opt.LEAVE) dialog.dismiss();
    }

    private void open(InteractionDialogPlugin next) {
        dialog.getOptionPanel().clearOptions();
        dialog.setPlugin(next);
        next.init(dialog);
    }

    @Override public void optionMousedOver(String optionText, Object optionData) {}
    @Override public void advance(float amount) {}
    @Override public void backFromEngagement(EngagementResultAPI battleResult) {}
    @Override public Object getContext() { return null; }
    @Override public Map<String, MemoryAPI> getMemoryMap() { return null; }
}
