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
        if (!PlayerSwap.isActive() || Global.getSector().getCampaignUI() == null
                || Global.getSector().getCampaignUI().isShowingDialog()) {
            return;
        }
        PlayerSwap.recover();
        Global.getSector().getCampaignUI().addMessage("Ghost Core Arena: your fleet was given back.",
                Misc.getHighlightColor());
    }
}
