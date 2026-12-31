package com.ghostcorearena.station;

import java.util.Map;
import java.util.TreeMap;

import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.campaign.PersistentUIDataAPI;
import com.fs.starfarer.api.campaign.PlanetAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.StarSystemAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.impl.campaign.ids.Factions;
import com.fs.starfarer.api.util.Misc;
import com.ghostcorearena.util.GCAConstants;
import com.ghostcorearena.util.GCALog;

/**
 * Where the Arena is: in Slay the Sector's station when it shares it, else on our own, placed once per save
 * (ADR 0003). Ours orbits the star of the most populated system, so it works in random sectors too. No market.
 */
public final class ArenaStation {
    private static final float FIRST_RADIUS = 2600f;
    private static final float LAST_RADIUS = 20000f;
    /** Slay the Sector puts its own station at 45 degrees, maybe on the same orbit. */
    private static final float ANGLE = 225f;

    private ArenaStation() {}

    /** The station, or null. Look it up each time: it can move. */
    public static SectorEntityToken get() {
        return SlayTheSector.sharesStation() ? Global.getSector().getEntityById(SlayTheSector.STATION) : own();
    }

    private static SectorEntityToken own() {
        return Global.getSector().getEntityById(GCAConstants.ARENA);
    }

    /** Called on every load. Slay the Sector may load after us, so its station may not exist yet. */
    public static void ensure() {
        if (SlayTheSector.sharesStation()) {
            removeOwn();
            return;
        }
        if (own() != null) return;
        StarSystemAPI system = mostPopulated();
        if (system == null) {
            GCALog.warn("No populated system: the Arena was not placed");
            return;
        }
        SectorEntityToken focus = system.getStar() != null ? system.getStar() : system.getCenter();
        SectorEntityToken arena = system.addCustomEntity(GCAConstants.ARENA, "Ghost Core Arena",
                GCAConstants.ARENA_TYPE, Factions.NEUTRAL);
        arena.addTag(GCAConstants.ARENA);
        arena.setCircularOrbit(focus, ANGLE, freeRadius(system, focus), 160f);
        GCALog.info("Arena placed in " + system.getName());
    }

    private static void removeOwn() {
        SectorEntityToken own = own();
        if (own == null) return;
        PersistentUIDataAPI ui = Global.getSector().getUIData();
        boolean clearCourse = ui != null && ui.getCourseTarget() == own;
        own.getContainingLocation().removeEntity(own);
        Global.getSector().addTransientScript(new MovedNotice(clearCourse));
        GCALog.info("Arena moved into the Descent Relay");
    }

    /** The first orbit that keeps clear of every planet's. */
    private static float freeRadius(StarSystemAPI system, SectorEntityToken focus) {
        float radius = FIRST_RADIUS;
        while (radius < LAST_RADIUS && !isFree(system, focus, radius)) radius += 300f;
        return radius;
    }

    private static boolean isFree(StarSystemAPI system, SectorEntityToken focus, float radius) {
        for (PlanetAPI p : system.getPlanets()) {
            if (p == focus) continue;
            float d = Misc.getDistance(p.getLocation(), focus.getLocation());
            if (Math.abs(d - radius) < p.getRadius() + 400f) return false;
        }
        return true;
    }

    private static StarSystemAPI mostPopulated() {
        // Sorted by id, so that a tie always gives the same system.
        Map<String, Integer> population = new TreeMap<>();
        for (MarketAPI m : Global.getSector().getEconomy().getMarketsCopy()) {
            if (m.isHidden() || m.getStarSystem() == null) continue;
            population.merge(m.getStarSystem().getId(), m.getSize(), Integer::sum);
        }
        String best = null;
        for (Map.Entry<String, Integer> e : population.entrySet()) {
            if (best == null || e.getValue() > population.get(best)) best = e.getKey();
        }
        if (best == null) return null;
        for (StarSystemAPI s : Global.getSector().getStarSystems()) if (s.getId().equals(best)) return s;
        return null;
    }
}
