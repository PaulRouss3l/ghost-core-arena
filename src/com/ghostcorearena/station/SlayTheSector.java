package com.ghostcorearena.station;

import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.ModSpecAPI;
import com.fs.starfarer.api.VersionInfoAPI;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;

/**
 * What we know of the sister mod Slay the Sector, without depending on it. With both mods installed, the Arena
 * is inside its station, the Descent Relay (ADR 0003).
 */
final class SlayTheSector {
    static final String STATION = "sts_hub";
    private static final String MOD = "slay_the_sector";
    private static final String DIALOG = "com.slaythesector.hub.HubDialog";
    /** First version that leaves us its station's menu. */
    private static final int[] FIRST_SHARING = {0, 5, 5};
    private static final String[] BUSY_KEYS = {"$sts_run_state", "$sts_home_fleet"};

    private SlayTheSector() {}

    static boolean isInstalled() {
        return Global.getSettings().getModManager().isModEnabled(MOD);
    }

    /** False for older versions, which open their own dialog: then each mod keeps its station. */
    static boolean sharesStation() {
        if (!isInstalled()) return false;
        ModSpecAPI spec = Global.getSettings().getModManager().getModSpec(MOD);
        VersionInfoAPI v = spec == null ? null : spec.getVersionInfo();
        if (v == null) return false;
        int[] have = {number(v.getMajor()), number(v.getMinor()), number(v.getPatch())};
        for (int i = 0; i < have.length; i++) {
            if (have[i] != FIRST_SHARING[i]) return have[i] > FIRST_SHARING[i];
        }
        return true;
    }

    /** The leading digits: "5-beta" is 5. */
    private static int number(String s) {
        int n = 0;
        for (int i = 0; s != null && i < s.length() && Character.isDigit(s.charAt(i)); i++) {
            n = n * 10 + s.charAt(i) - '0';
        }
        return n;
    }

    /** True while the player flies its Run fleet, or while the real fleet is still stored in its station. */
    static boolean isBusy() {
        MemoryAPI memory = Global.getSector().getMemoryWithoutUpdate();
        for (String key : BUSY_KEYS) if (memory.contains(key)) return true;
        return false;
    }

    static InteractionDialogPlugin newDialog() {
        return (InteractionDialogPlugin) Global.getSettings().getInstanceOfScript(DIALOG);
    }
}
