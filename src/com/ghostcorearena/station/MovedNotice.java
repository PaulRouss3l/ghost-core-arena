package com.ghostcorearena.station;

import com.fs.starfarer.api.EveryFrameScript;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.util.Misc;

/** Tells the player once that the Arena moved. The campaign UI is not ready while a save loads. */
final class MovedNotice implements EveryFrameScript {
    private final boolean clearCourse;
    private boolean done;

    MovedNotice(boolean clearCourse) {
        this.clearCourse = clearCourse;
    }

    @Override
    public boolean isDone() {
        return done;
    }

    @Override
    public boolean runWhilePaused() {
        return true;
    }

    @Override
    public void advance(float amount) {
        if (done || Global.getSector().getCampaignUI() == null) return;
        done = true;
        if (clearCourse) Global.getSector().getCampaignUI().clearLaidInCourse();
        Global.getSector().getCampaignUI().addMessage("The Ghost Core Arena moved into the Descent Relay.",
                Misc.getHighlightColor());
    }
}
