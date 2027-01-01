package com.ghostcorearena.reward;

import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.AddRemoveCommodity;
import com.fs.starfarer.api.util.Misc;
import com.ghostcorearena.net.Messages.Earnings;
import com.ghostcorearena.net.Messages.GhostWin;
import com.ghostcorearena.rules.Payout;
import com.ghostcorearena.run.ArenaRun;
import com.ghostcorearena.util.GCAConstants;
import com.ghostcorearena.util.GCALog;

/** Puts what a Run earned in the real fleet's cargo. Never call it while the Run fleet is in its place. */
public final class Rewards {
    /** Beaten players named at once. */
    private static final int MAX_NAMES = 5;

    private Rewards() {}

    /** Call once, when the Run is over. */
    public static void payRun(ArenaRun run, TextPanelAPI text) {
        int credits = payRun(run);
        if (credits > 0) AddRemoveCommodity.addCreditsGainText(credits, text);
    }

    /** The same without a dialog to tell it in. Returns what was paid. */
    public static int payRun(ArenaRun run) {
        int credits = Payout.credits(run.wins);
        if (credits == 0) return 0;
        cargo().getCredits().add(credits);
        GCALog.info("Paid " + credits + " credits for " + run.wins + " wins");
        return credits;
    }

    /** Call once per Run, at the win that completes it. */
    public static void giveGhostCore(TextPanelAPI text) {
        cargo().addCommodity(GCAConstants.GHOST_CORE, 1);
        AddRemoveCommodity.addCommodityGainText(GCAConstants.GHOST_CORE, 1, text);
        GCALog.info("Gave a Ghost Core");
    }

    /**
     * Pays what this save has not collected yet of the server's lifetime total. A campaign that meets the Arena for
     * the first time starts from the current total.
     */
    public static void payGhostEarnings(Earnings earnings, TextPanelAPI text) {
        MemoryAPI memory = Global.getSector().getMemoryWithoutUpdate();
        Object collected = memory.get(GCAConstants.MEM_EARNED);
        memory.set(GCAConstants.MEM_EARNED, earnings.total());
        // The total is lower after the player deleted their data and came back.
        if (!(collected instanceof Long) || (Long) collected >= earnings.total()) return;
        long credits = earnings.total() - (Long) collected;
        text.addPara("While you were away, your Ghost Fleets won fights for you.", Misc.getPositiveHighlightColor());
        long shown = 0;
        int names = 0;
        for (GhostWin w : earnings.recent()) {
            if (w.credits() == 0) continue;
            shown += w.credits();
            if (shown > credits || names == MAX_NAMES) break;
            names++;
            text.addPara("%s, at Run Cycle %s", Misc.getGrayColor(), Misc.getHighlightColor(), w.beaten(),
                    "" + w.cycle());
        }
        cargo().getCredits().add(credits);
        AddRemoveCommodity.addCreditsGainText((int) credits, text);
        GCALog.info("Paid " + credits + " credits of Ghost Earnings");
    }

    private static CargoAPI cargo() {
        return Global.getSector().getPlayerFleet().getCargo();
    }
}
