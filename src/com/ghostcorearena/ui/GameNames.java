package com.ghostcorearena.ui;

import java.awt.Color;

import com.fs.starfarer.api.Global;
import com.ghostcorearena.rules.Officer;
import com.ghostcorearena.rules.Rarity;
import com.ghostcorearena.rules.Refusal;

/** Player-facing names. The game's fonts are ASCII only. */
public final class GameNames {
    private static final Color[] RARITY_COLORS = {new Color(159, 176, 182), new Color(98, 196, 106),
            new Color(77, 157, 255), new Color(184, 115, 240), new Color(255, 165, 61)};
    private static final String[] RARITIES = {"Common", "Uncommon", "Rare", "Epic", "Legendary"};

    private GameNames() {}

    public static String hull(String hullId) {
        return Global.getSettings().getHullSpec(hullId).getHullName();
    }

    static String rarity(Rarity r) {
        return RARITIES[r.ordinal()];
    }

    static Color color(Rarity r) {
        return RARITY_COLORS[r.ordinal()];
    }

    /** "aggressive" becomes "Aggressive". */
    static String personality(String id) {
        return Character.toUpperCase(id.charAt(0)) + id.substring(1);
    }

    static String skills(Officer o) {
        StringBuilder b = new StringBuilder();
        for (String id : o.skills) {
            // A skill can disappear with its mod.
            if (!Global.getSettings().getSkillIds().contains(id)) continue;
            b.append(b.length() == 0 ? "" : ", ").append(Global.getSettings().getSkillSpec(id).getName());
        }
        return b.toString();
    }

    static String refusal(Refusal r) {
        switch (r) {
            case NO_OFFER: return "Already sold.";
            case NO_FRAGMENTS: return "Not enough Fragments.";
            case NO_ROOM: return "The Bench is full.";
            case OVER_DP_LIMIT: return "Over the DP Limit.";
            case LAST_ACTIVE_SHIP: return "Your fleet needs at least one ship.";
            case NOT_ACTIVE: return "Only a ship of the fleet can lead it.";
            case ALREADY_THERE: return "Already there.";
            case MAX_TIER: return "The Shop is at its highest Tier.";
            case MERGE_PENDING: return "Choose the new officer first.";
            default: return "";
        }
    }
}
