package com.ghostcorearena.combat;

import com.fs.starfarer.api.EveryFrameScript;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.util.Misc;

/** Safety net, added on every load: outside of a dialog, the player always has the real fleet and skills. */
public final class SwapGuard implements EveryFrameScript {
    @Override
    public boolean isDone() {
        return false;
    }

    @Override
    public boolean runWhilePaused() {
        return true;
    }

    @Override
    public void advance(float amount) {
        giveBack();
    }

    /** Returns true once it gave the real fleet back; false when nothing was set aside or the game is not ready. */
    public static boolean giveBack() {
        if (!PlayerSwap.isActive() || Global.getSector().getCampaignUI() == null
                || Global.getSector().getCampaignUI().isShowingDialog()) {
            return false;
        }
        PlayerSwap.recover();
        Global.getSector().getCampaignUI().addMessage("Ghost Core Arena: your fleet was given back.",
                Misc.getHighlightColor());
        return true;
    }
}
