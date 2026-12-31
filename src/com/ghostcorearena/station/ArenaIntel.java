package com.ghostcorearena.station;

import java.awt.Color;
import java.util.Set;

import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.impl.campaign.intel.BaseIntelPlugin;
import com.fs.starfarer.api.ui.IntelUIAPI;
import com.fs.starfarer.api.ui.SectorMapAPI;
import com.fs.starfarer.api.ui.TooltipMakerAPI;
import com.fs.starfarer.api.util.Misc;
import com.ghostcorearena.run.ArenaRun;
import com.ghostcorearena.run.RunManager;

/** Permanent intel entry that leads to the Arena. Saved; it looks the station up each time. */
public class ArenaIntel extends BaseIntelPlugin {
    private static final String TAG = "Ghost Core Arena";
    private static final String SHOW = "gca_show";
    private static final String COURSE = "gca_course";

    public ArenaIntel() {
        setImportant(true);
    }

    /** Adds the entry once per save. */
    public static void ensure() {
        if (Global.getSector().getIntelManager().hasIntelOfClass(ArenaIntel.class)) return;
        Global.getSector().getIntelManager().addIntel(new ArenaIntel(), false);
    }

    @Override
    protected String getName() {
        return "Ghost Core Arena";
    }

    @Override
    protected void addBulletPoints(TooltipMakerAPI info, ListInfoMode mode, boolean isUpdate, Color tc, float initPad) {
        ArenaRun run = RunManager.get();
        if (run != null) {
            info.addPara("Run paused at Run Cycle %s", initPad, tc, Misc.getHighlightColor(), "" + run.shop.cycle);
            return;
        }
        SectorEntityToken arena = ArenaStation.get();
        if (arena == null || arena.getStarSystem() == null) return;
        info.addPara("Open in the %s", initPad, tc, Misc.getHighlightColor(),
                arena.getStarSystem().getNameWithLowercaseType());
    }

    @Override
    public void createSmallDescription(TooltipMakerAPI info, float width, float height) {
        Color h = Misc.getHighlightColor();
        if (ArenaStation.get() == null) {
            info.addPara("The Arena has no station in this Sector.", Misc.getNegativeHighlightColor(), 0f);
            return;
        }
        info.addPara("A Ghost Core remembers every fleet that ever fought in its Arena, and flies them again.", 0f);
        info.addPara("Pick a faction, receive one ship and build a fleet in the %s between fights. Three copies of a "
                + "ship %s into a stronger one with its own officer.", 10f, h, "Shop", "merge");
        info.addPara("%s end a Run. %s win it.", 10f, h, "Three losses", "Ten victories");
        info.addPara("Your own fleet stays docked and is never at risk.", 10f);
        if (SlayTheSector.isInstalled() && !SlayTheSector.sharesStation()) {
            info.addPara("Update Slay the Sector to have both in the same station.", Misc.getGrayColor(), 10f);
        }
        addGenericButton(info, width, "Show on map", SHOW);
        addGenericButton(info, width, "Lay in course", COURSE);
    }

    @Override
    public void buttonPressConfirmed(Object buttonId, IntelUIAPI ui) {
        SectorEntityToken arena = ArenaStation.get();
        if (arena == null) return;
        if (SHOW.equals(buttonId)) {
            ui.showOnMap(arena);
        } else if (COURSE.equals(buttonId)) {
            Global.getSector().layInCourseFor(arena);
            ui.updateUIForItem(this);
        }
    }

    @Override
    public String getIcon() {
        return Global.getSettings().getSpriteName("intel", "gca_arena_icon");
    }

    @Override
    public Set<String> getIntelTags(SectorMapAPI map) {
        Set<String> tags = super.getIntelTags(map);
        tags.add(TAG);
        return tags;
    }

    @Override
    public SectorEntityToken getMapLocation(SectorMapAPI map) {
        return ArenaStation.get();
    }

    @Override
    public boolean shouldRemoveIntel() {
        return false;
    }
}
