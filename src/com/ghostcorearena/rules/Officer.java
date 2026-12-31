package com.ghostcorearena.rules;

import java.io.Serializable;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Random;

/** The officer a merged ship carries. Saved with the Run. */
public final class Officer implements Serializable {
    private static final long serialVersionUID = 1L;

    public String personality;
    public int level;
    public ArrayList<String> skills = new ArrayList<>();

    /** Level given by a Star Level; 0 means no officer. */
    public static int levelFor(int stars) {
        return stars == 2 ? 2 : stars == 3 ? 5 : 0;
    }

    /** An officer for this Star Level with random skills, one per level. */
    public static Officer roll(int stars, String personality, List<String> skillIds, Random random) {
        Officer o = new Officer();
        o.personality = personality;
        o.level = levelFor(stars);
        List<String> left = new ArrayList<>(skillIds);
        Collections.shuffle(left, random);
        o.skills.addAll(left.subList(0, Math.min(o.level, left.size())));
        return o;
    }
}
