package com.ghostcorearena.combat;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.lwjgl.util.vector.Vector2f;

import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.LocationAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.characters.MutableCharacterStatsAPI;
import com.fs.starfarer.api.characters.MutableCharacterStatsAPI.SkillLevelAPI;
import com.ghostcorearena.rules.Officer;
import com.ghostcorearena.util.GCAConstants;
import com.ghostcorearena.util.GCALog;

/**
 * Puts the Run fleet in the place of the player's real fleet for one fight, and the player's skills aside. What
 * was replaced waits in sector memory, so it is not lost even if a save happens in between.
 */
public final class PlayerSwap {
    private static final String FLEET = "fleet";
    private static final String SKILLS = "skills";
    private static final String ABILITIES = "abilities";

    private PlayerSwap() {}

    public static boolean isActive() {
        return memory().contains(GCAConstants.MEM_SWAP);
    }

    /** @param lent the flagship's officer, whose skills the player gets for this fight, or null */
    static void begin(CampaignFleetAPI runFleet, Officer lent) {
        if (isActive()) throw new IllegalStateException("The real fleet is already set aside");
        CampaignFleetAPI home = Global.getSector().getPlayerFleet();
        LocationAPI location = home.getContainingLocation();
        Vector2f at = new Vector2f(home.getLocation());
        MutableCharacterStatsAPI stats = Global.getSector().getPlayerStats();

        HashMap<String, Object> saved = new HashMap<>();
        saved.put(FLEET, home);
        saved.put(SKILLS, levels(stats));
        saved.put(ABILITIES, new ArrayList<>(Global.getSector().getCharacterData().getAbilities()));
        memory().set(GCAConstants.MEM_SWAP, saved);

        become(runFleet, location, at);
        location.removeEntity(home);
        HashMap<String, Float> forFight = new HashMap<>();
        if (lent != null) for (String id : ArenaFight.knownSkills(lent)) forFight.put(id, 1f);
        setLevels(stats, forFight, false);
    }

    /** Gives the player everything back. Does nothing when nothing is set aside. */
    @SuppressWarnings("unchecked")
    public static void restore() {
        if (!isActive()) return;
        Map<String, Object> saved = (Map<String, Object>) memory().get(GCAConstants.MEM_SWAP);
        CampaignFleetAPI home = (CampaignFleetAPI) saved.get(FLEET);
        // Skills first: without them, the real ships could lose combat readiness as soon as they are back.
        MutableCharacterStatsAPI stats = Global.getSector().getPlayerStats();
        if (stats.getFleet() != home) stats.setFleet(home);
        setLevels(stats, (Map<String, Float>) saved.get(SKILLS), true);
        CampaignFleetAPI runFleet = Global.getSector().getPlayerFleet();
        if (runFleet != home) {
            LocationAPI location = runFleet.getContainingLocation();
            become(home, location, new Vector2f(runFleet.getLocation()));
            // getContainingLocation() stays set after removeEntity(), so ask the location itself.
            if (location.getFleets().contains(runFleet)) location.removeEntity(runFleet);
        }
        // Some skills grant an ability, which goes away with them.
        for (String id : (List<String>) saved.get(ABILITIES)) {
            if (!Global.getSector().getCharacterData().getAbilities().contains(id)) {
                Global.getSector().getCharacterData().addAbility(id);
            }
            if (!home.hasAbility(id)) home.addAbility(id);
        }
        home.getFleetData().setSyncNeeded();
        home.getFleetData().syncIfNeeded();
        memory().unset(GCAConstants.MEM_SWAP);
    }

    private static void become(CampaignFleetAPI fleet, LocationAPI location, Vector2f at) {
        Global.getSector().setPlayerFleet(fleet);
        if (!location.getFleets().contains(fleet)) location.addEntity(fleet);
        fleet.setLocation(at.x, at.y);
        Global.getSector().getCampaignUI().resetViewOffset();
    }

    private static HashMap<String, Float> levels(MutableCharacterStatsAPI stats) {
        HashMap<String, Float> levels = new HashMap<>();
        for (SkillLevelAPI s : stats.getSkillsCopy()) {
            if (!s.getSkill().isAptitudeEffect() && s.getLevel() > 0f) levels.put(s.getSkill().getId(), s.getLevel());
        }
        return levels;
    }

    private static void setLevels(MutableCharacterStatsAPI stats, Map<String, Float> levels, boolean colonies) {
        stats.setSkipRefresh(true);
        try {
            for (String id : levels(stats).keySet()) if (!levels.containsKey(id)) stats.setSkillLevel(id, 0f);
            for (Map.Entry<String, Float> e : levels.entrySet()) stats.setSkillLevel(e.getKey(), e.getValue());
        } finally {
            stats.setSkipRefresh(false);
        }
        stats.refreshCharacterStatsEffects(colonies);
    }

    private static MemoryAPI memory() {
        return Global.getSector().getMemoryWithoutUpdate();
    }

    static void recover() {
        GCALog.warn("The real fleet was still set aside outside of a fight: giving it back");
        restore();
    }
}
