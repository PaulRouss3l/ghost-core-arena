package com.ghostcorearena.online;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;

import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.ModSpecAPI;
import com.ghostcorearena.rules.HullFacts;
import com.ghostcorearena.run.GameHulls;
import com.ghostcorearena.util.GCAConstants;

/** The installed mods, as far as the server is concerned. */
final class ModSet {
    private ModSet() {}

    /**
     * Players only meet when this is equal. Utility mods do not count, and neither do we: our updates would
     * otherwise separate the players who have them from the others, and the server already sets the oldest version.
     */
    static String fingerprint() {
        List<String> mods = new ArrayList<>();
        for (ModSpecAPI m : Global.getSettings().getModManager().getEnabledModsCopy()) {
            if (m.isUtility() || m.getId().equals(GCAConstants.MOD_ID)) continue;
            mods.add(m.getId() + "@" + m.getVersion());
        }
        mods.sort(null);
        String text = Global.getSettings().getGameVersion() + "\n" + String.join("\n", mods);
        try {
            byte[] hash = MessageDigest.getInstance("SHA-256").digest(text.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(hash);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    /** The hulls that could be sold: the others would only make the message bigger. */
    static List<HullFacts> hulls() {
        List<HullFacts> l = GameHulls.facts();
        l.removeIf(h -> !h.ship || h.variants.isEmpty() || !h.id.equals(h.baseId));
        return l;
    }

    static String ownVersion() {
        return Global.getSettings().getModManager().getModSpec(GCAConstants.MOD_ID).getVersion();
    }
}
