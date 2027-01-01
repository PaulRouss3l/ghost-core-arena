package com.ghostcorearena.rules;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.IntStream;

/**
 * Looks for hulls that are too good for what they cost. No fight is played: a fleet's strength is the sum of its
 * fleet points, half more per star, so this only gives leads for playtests. Run it with ./test.sh --hulls.
 */
public final class HullSimulation {
    private static final int RUNS = 20_000;
    private static final int[] CYCLES = {3, 6, 10};
    private static final int SHOWN = 12;
    /** A hull seen less often than this says nothing. */
    private static final int MIN_FLEETS = 200;

    private HullSimulation() {}

    private static final class Tally {
        int fleets;
        double edge;
    }

    public static void main(String[] args) {
        List<List<List<RunShip>>> runs = IntStream.range(0, RUNS).parallel().mapToObj(HullSimulation::play).toList();
        Map<String, Tally> tallies = new TreeMap<>();
        for (int c = 0; c < CYCLES.length; c++) {
            double mean = 0;
            for (List<List<RunShip>> run : runs) mean += strength(run.get(c)) / RUNS;
            for (List<List<RunShip>> run : runs) {
                double edge = strength(run.get(c)) / mean - 1;
                run.get(c).stream().map(s -> s.hullId).distinct().forEach(id -> {
                    Tally t = tallies.computeIfAbsent(id, k -> new Tally());
                    t.fleets++;
                    t.edge += edge;
                });
            }
        }
        List<PoolShip> ships = new ArrayList<>(Vanilla.POOL.ships());
        System.out.println(RUNS + " bot Runs, fleets at Cycles 3, 6 and 10. Edge: fleets with this hull against the average fleet");
        print("Most fleet points per DP", ships, Comparator.comparingDouble(HullSimulation::perDp).reversed(), tallies);
        print("Fewest fleet points per DP", ships, Comparator.comparingDouble(HullSimulation::perDp), tallies);
        print("Most fleet points per Fragment", ships, Comparator.comparingDouble(HullSimulation::perFragment).reversed(), tallies);
        ships.removeIf(s -> !tallies.containsKey(s.hullId) || tallies.get(s.hullId).fleets < MIN_FLEETS);
        print("Best edge", ships, Comparator.comparingDouble((PoolShip s) -> edge(s, tallies)).reversed(), tallies);
    }

    private static List<List<RunShip>> play(int seed) {
        BotPlayer bot = FleetCheckTest.bot(seed);
        List<List<RunShip>> fleets = new ArrayList<>();
        for (int cycle : CYCLES) {
            List<RunShip> copy = new ArrayList<>();
            for (RunShip s : bot.playTo(cycle).active()) {
                RunShip c = new RunShip();
                c.hullId = s.hullId;
                c.stars = s.stars;
                copy.add(c);
            }
            fleets.add(copy);
        }
        return fleets;
    }

    private static int points(String hullId) {
        for (HullFacts f : Vanilla.HULLS) if (f.id.equals(hullId)) return f.fleetPoints;
        throw new IllegalArgumentException(hullId);
    }

    private static final Map<String, Integer> POINTS = new TreeMap<>();
    static {
        for (PoolShip s : Vanilla.POOL.ships()) POINTS.put(s.hullId, points(s.hullId));
    }

    private static double strength(List<RunShip> fleet) {
        double sum = 0;
        for (RunShip s : fleet) sum += POINTS.get(s.hullId) * (1 + 0.5 * (s.stars - 1));
        return sum;
    }

    private static double perDp(PoolShip s) {
        return POINTS.get(s.hullId) / (double) s.dp;
    }

    private static double perFragment(PoolShip s) {
        return POINTS.get(s.hullId) / (double) ShopRules.builtIn().price(s.rarity);
    }

    private static double edge(PoolShip s, Map<String, Tally> tallies) {
        Tally t = tallies.get(s.hullId);
        return t == null ? 0 : t.edge / t.fleets;
    }

    private static void print(String title, List<PoolShip> ships, Comparator<PoolShip> order, Map<String, Tally> tallies) {
        System.out.printf("%n%s%n%-18s %-10s %3s %3s %6s %7s %7s %7s%n", title, "Hull", "Rarity", "FP", "DP", "FP/DP",
                "FP/Frag", "Edge", "Fleets");
        ships.stream().sorted(order).limit(SHOWN).forEach(s -> System.out.printf(Locale.ROOT,
                "%-18s %-10s %3d %3d %6.2f %7.2f %6.1f%% %7d%n", s.hullId, s.rarity, POINTS.get(s.hullId), s.dp,
                perDp(s), perFragment(s), 100 * edge(s, tallies),
                tallies.containsKey(s.hullId) ? tallies.get(s.hullId).fleets : 0));
    }
}
