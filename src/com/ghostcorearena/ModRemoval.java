package com.ghostcorearena;

import java.util.ArrayList;
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Random;
import java.util.Set;

import com.fs.starfarer.api.EveryFrameScript;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.LocationAPI;
import com.fs.starfarer.api.campaign.PersistentUIDataAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.comm.IntelInfoPlugin;
import com.fs.starfarer.api.campaign.econ.Industry;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.econ.SubmarketAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.fleet.FleetMemberAPI;
import com.fs.starfarer.api.impl.campaign.ids.Commodities;
import com.fs.starfarer.api.impl.campaign.ids.Factions;
import com.fs.starfarer.api.util.Misc;
import com.ghostcorearena.combat.PlayerSwap;
import com.ghostcorearena.combat.SwapGuard;
import com.ghostcorearena.reward.Rewards;
import com.ghostcorearena.run.ArenaRun;
import com.ghostcorearena.run.RunManager;
import com.ghostcorearena.util.GCAConstants;
import com.ghostcorearena.util.GCALog;

/**
 * Strips what the mod keeps in a save, so the save loads once the mod is disabled: our intel, our station, our
 * memory keys. Ghost Cores become Beta Cores wherever they are, so the player keeps something for them.
 * A Run in progress is abandoned, and pays its credits; the player's own fleet comes back if a fight had it set aside.
 * Runs on game load, instead of our usual setup, when {@code gca_prepareRemoval} is true.
 */
final class ModRemoval {
    private static final String REPLACEMENT = Commodities.BETA_CORE;

    private final SectorAPI sector = Global.getSector();
    private final Random random = new Random();
    private int cores;

    private ModRemoval() {}

    static boolean isAsked() {
        return Global.getSettings().getBoolean("gca_prepareRemoval");
    }

    /** Cleans the save. Nothing of ours may be added to it again. */
    static void run() {
        if (PlayerSwap.isActive()) Global.getSector().addTransientScript(new AfterFight());
        else new ModRemoval().strip();
    }

    private void strip() {
        String runText = closeRun();
        int intel = 0;
        for (IntelInfoPlugin i : new ArrayList<>(sector.getIntelManager().getIntel())) {
            if (!i.getClass().getName().startsWith("com.ghostcorearena.")) continue;
            sector.getIntelManager().removeIntel(i);
            intel++;
        }

        int stations = 0;
        boolean clearCourse = false;
        PersistentUIDataAPI ui = sector.getUIData();
        // Storage in abandoned stations belongs to markets that the economy does not list.
        Set<MarketAPI> markets = Collections.newSetFromMap(new IdentityHashMap<>());
        markets.addAll(sector.getEconomy().getMarketsCopy());
        for (LocationAPI location : sector.getAllLocations()) {
            for (SectorEntityToken e : new ArrayList<>(location.getAllEntities())) {
                if (GCAConstants.ARENA_TYPE.equals(e.getCustomEntityType())) {
                    if (ui != null && ui.getCourseTarget() == e) clearCourse = true;
                    location.removeEntity(e);
                    stations++;
                    continue;
                }
                if (e.getMarket() != null) markets.add(e.getMarket());
                replaceIn(e.getCargo());
            }
            for (CampaignFleetAPI f : location.getFleets()) replaceCaptains(f.getFleetData());
        }
        for (MarketAPI m : markets) {
            for (SubmarketAPI s : m.getSubmarketsCopy()) replaceIn(s.getCargoNullOk());
            for (Industry i : m.getIndustries()) {
                if (!GCAConstants.GHOST_CORE.equals(i.getAICoreId())) continue;
                i.setAICoreId(REPLACEMENT);
                cores++;
            }
        }

        int keys = unsetOurKeys(sector.getMemoryWithoutUpdate());
        sector.unregisterPlugin(GCAConstants.CAMPAIGN_PLUGIN);
        GCALog.info("Prepared for removal: " + intel + " intel entries, " + stations + " stations, " + keys
                + " memory keys, " + cores + " Ghost Cores made Beta Cores");
        String coresText = cores == 0 ? "" : " Your Ghost Cores became Beta Cores.";
        sector.addTransientScript(new Notice("Ghost Core Arena removed from this save." + runText + coresText
                + " Save, quit, then disable the mod in the launcher.", clearCourse));
    }

    /** Same as abandoning the Run at the Arena. The server closes its side by itself after a while. */
    private static String closeRun() {
        ArenaRun run = RunManager.get();
        if (run == null) return "";
        RunManager.end();
        int credits = Rewards.payRun(run);
        return " Your Run was closed" + (credits == 0 ? "." : ", and paid " + Misc.getDGSCredits(credits) + ".");
    }

    private void replaceIn(CargoAPI cargo) {
        if (cargo == null) return;
        float n = cargo.getCommodityQuantity(GCAConstants.GHOST_CORE);
        if (n > 0) {
            cargo.removeCommodity(GCAConstants.GHOST_CORE, n);
            cargo.addCommodity(REPLACEMENT, n);
            cores += Math.round(n);
        }
        replaceCaptains(cargo.getMothballedShips());
    }

    private void replaceCaptains(FleetDataAPI fleet) {
        if (fleet == null) return;
        for (FleetMemberAPI ship : fleet.getMembersListCopy()) {
            PersonAPI captain = ship.getCaptain();
            if (captain == null || !GCAConstants.GHOST_CORE.equals(captain.getAICoreId())) continue;
            ship.setCaptain(Misc.getAICoreOfficerPlugin(REPLACEMENT).createPerson(REPLACEMENT, Factions.PLAYER, random));
            cores++;
        }
    }

    private static int unsetOurKeys(MemoryAPI memory) {
        int n = 0;
        for (String key : new ArrayList<>(memory.getKeys())) {
            if (!key.startsWith("$gca_")) continue;
            memory.unset(key);
            n++;
        }
        return n;
    }

    /** The save was made while the Run fleet was in the player's place: the real one first, once the game is ready. */
    private static final class AfterFight implements EveryFrameScript {
        private boolean done;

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
            if (done || !SwapGuard.giveBack()) return;
            done = true;
            new ModRemoval().strip();
        }
    }

    /** Tells the player the outcome. The campaign UI is not ready while a save loads. */
    private static final class Notice implements EveryFrameScript {
        private final String text;
        private final boolean clearCourse;
        private boolean done;

        Notice(String text, boolean clearCourse) {
            this.text = text;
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
            Global.getSector().getCampaignUI().addMessage(text, Misc.getHighlightColor());
        }
    }
}
