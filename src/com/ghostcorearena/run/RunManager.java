package com.ghostcorearena.run;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;

import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.ghostcorearena.rules.BotPlayer;
import com.ghostcorearena.rules.PoolShip;
import com.ghostcorearena.rules.RunGoal;
import com.ghostcorearena.rules.RunShip;
import com.ghostcorearena.rules.ShipPool;
import com.ghostcorearena.rules.Shop;
import com.ghostcorearena.rules.ShopRules;
import com.ghostcorearena.util.GCAConstants;
import com.ghostcorearena.util.GCALog;

/** Starts, finds and ends the Run of the current save. */
public final class RunManager {
    public static final int WINS = RunGoal.WINS;
    public static final int LOSSES = RunGoal.LOSSES;
    private RunManager() {}

    private static MemoryAPI memory() {
        return Global.getSector().getMemoryWithoutUpdate();
    }

    /** The active Run, or null. */
    public static ArenaRun get() {
        return (ArenaRun) memory().get(GCAConstants.MEM_RUN);
    }

    /** The Shop of a Run; every action on it changes the saved state. */
    public static Shop shop(ArenaRun run) {
        return new Shop(run.shop, run.rules, pool(run), new SavedRandom(run));
    }

    /** The Run Pool, without the hulls whose mod is gone. Runs started before Run Pools existed use every hull. */
    public static ShipPool pool(ArenaRun run) {
        return run.pool == null ? GameHulls.pool() : GameHulls.pool().only(run.pool);
    }

    /** Factions that can give a starting ship, by name. */
    public static List<FactionAPI> startingFactions() {
        List<FactionAPI> l = new ArrayList<>();
        for (FactionAPI f : Global.getSector().getAllFactions()) {
            if (f.isPlayerFaction() || !f.isShowInIntelTab()) continue;
            if (startingShip(f, new Random(0)) != null) l.add(f);
        }
        l.sort((a, b) -> a.getDisplayName().compareToIgnoreCase(b.getDisplayName()));
        return l;
    }

    private static PoolShip startingShip(FactionAPI f, Random random) {
        return GameHulls.pool().pickStartingShip(GameHulls.baseHulls(f.getKnownShips()), random);
    }

    public static ArenaRun begin(FactionAPI faction) {
        ArenaRun run = new ArenaRun();
        run.factionId = faction.getId();
        // Not security-sensitive: the seed of a single-player Shop.
        run.randomState = new Random().nextLong() & ((1L << 48) - 1); // nosemgrep: java-lang-security-audit-crypto-weak-random
        run.rules = ShopRules.builtIn();
        Random random = new SavedRandom(run);
        PoolShip ship = startingShip(faction, random);
        run.startingHullId = ship.hullId;
        ShipPool pool = GameHulls.pool().drawForRun(ship, GameHulls.baseHulls(faction.getKnownShips()), run.rules,
                random);
        run.pool = new ArrayList<>(pool.hullIds());
        run.shop = Shop.start(ship, run.rules, pool, random).state();
        memory().set(GCAConstants.MEM_RUN, run);
        GCALog.info("Run started: " + run.factionId + ", " + ship.hullId + ", Run Pool of " + pool.size() + " hulls");
        return run;
    }

    /** Locks the fleet and picks this Cycle's opponent. Does nothing if there is one already. */
    public static void lockFleet(ArenaRun run) {
        if (run.opponent != null) return;
        Random random = new Random(new SavedRandom(run).nextLong());
        List<FactionAPI> factions = startingFactions();
        FactionAPI faction = factions.get(random.nextInt(factions.size()));
        PoolShip ship = startingShip(faction, random);
        ShipPool pool = GameHulls.pool().drawForRun(ship, GameHulls.baseHulls(faction.getKnownShips()), run.rules,
                random);
        Shop shop = new BotPlayer(ship, run.rules, pool, GameHulls.officerSkills(), random).playTo(run.shop.cycle);
        Opponent o = new Opponent();
        o.name = "Bot Fleet";
        o.factionId = faction.getId();
        o.ships.addAll(shop.active());
        o.flagship = shop.state().flagship;
        run.opponent = o;
    }

    /** Counts a fight and opens the next Cycle. Returns false when the Run is over. */
    public static boolean fightOver(ArenaRun run, boolean won) {
        run.opponent = null;
        if (won) run.wins++;
        else run.losses++;
        if (run.losses >= LOSSES) {
            end();
            return false;
        }
        shop(run).nextCycle();
        return true;
    }

    /** True from the 10th win until the player goes Endless or ends the Run. */
    public static boolean isWon(ArenaRun run) {
        return run.wins >= WINS && !run.endless;
    }

    /**
     * Makes the Run match the installed mods. Ends it and returns false when none of its ships exist any more.
     */
    public static boolean repair(ArenaRun run) {
        int before = run.shop.ships.size();
        boolean playable = shop(run).dropMissingHulls();
        int lost = before - run.shop.ships.size();
        if (lost > 0) GCALog.warn("The Run lost " + lost + " ship(s) whose hull is no longer in the Ship Pool");
        if (!playable) end();
        if (run.opponent != null) {
            for (RunShip s : run.opponent.ships) {
                if (GameHulls.pool().get(s.hullId) != null) continue;
                run.opponent = null;
                break;
            }
        }
        return playable;
    }

    public static void end() {
        ArenaRun run = get();
        if (run == null) return;
        memory().unset(GCAConstants.MEM_RUN);
        GCALog.info("Run ended at Run Cycle " + run.shop.cycle + ", " + run.wins + " wins, " + run.losses + " losses");
    }
}
