package com.ghostcorearena.reward;

import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.AddRemoveCommodity;
import com.ghostcorearena.rules.Payout;
import com.ghostcorearena.run.ArenaRun;
import com.ghostcorearena.util.GCAConstants;
import com.ghostcorearena.util.GCALog;

/** Puts what a Run earned in the real fleet's cargo. Never call it while the Run fleet is in its place. */
public final class Rewards {
    private Rewards() {}

    /** Call once, when the Run is over. */
    public static void payRun(ArenaRun run, TextPanelAPI text) {
        int credits = Payout.credits(run.wins);
        if (credits == 0) return;
        cargo().getCredits().add(credits);
        AddRemoveCommodity.addCreditsGainText(credits, text);
        GCALog.info("Paid " + credits + " credits for " + run.wins + " wins");
    }

    /** Call once per Run, at the win that completes it. */
    public static void giveGhostCore(TextPanelAPI text) {
        cargo().addCommodity(GCAConstants.GHOST_CORE, 1);
        AddRemoveCommodity.addCommodityGainText(GCAConstants.GHOST_CORE, 1, text);
        GCALog.info("Gave a Ghost Core");
    }

    private static CargoAPI cargo() {
        return Global.getSector().getPlayerFleet().getCargo();
    }
}
