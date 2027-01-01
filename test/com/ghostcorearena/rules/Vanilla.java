package com.ghostcorearena.rules;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** The vanilla hulls, read from test/data. */
public final class Vanilla {
    public static final List<HullFacts> HULLS = load();
    public static final ShipPool POOL = ShipPool.build(HULLS, Map.of());
    public static final List<String> SKILLS = List.of("helmsmanship", "combat_endurance", "impact_mitigation",
            "damage_control", "target_analysis", "point_defense", "gunnery_implants");

    private Vanilla() {}

    private static List<HullFacts> load() {
        List<HullFacts> l = new ArrayList<>();
        try (BufferedReader in = new BufferedReader(new InputStreamReader(
                Vanilla.class.getResourceAsStream("/vanilla_hulls.csv"), StandardCharsets.UTF_8))) {
            for (String line : in.lines().toList()) {
                if (line.startsWith("#") || line.startsWith("id;")) continue;
                String[] c = line.split(";", -1);
                l.add(new HullFacts(c[0], c[0], Integer.parseInt(c[1]), Integer.parseInt(c[2]),
                        Float.parseFloat(c[3]), Boolean.parseBoolean(c[4]), Boolean.parseBoolean(c[5]),
                        set(c[6]), set(c[7]), c[8].isEmpty() ? List.of() : List.of(c[8])));
            }
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
        return l;
    }

    private static Set<String> set(String s) {
        return s.isEmpty() ? Set.of() : Set.of(s.split(","));
    }
}
