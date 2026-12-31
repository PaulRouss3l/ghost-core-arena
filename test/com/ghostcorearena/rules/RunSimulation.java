package com.ghostcorearena.rules;

import java.util.List;
import java.util.Locale;
import java.util.stream.IntStream;

/** Plays many bot Runs and prints what the Shop's numbers give per Cycle. Run it with ./test.sh --sim. */
public final class RunSimulation {
    private static final int RUNS = 20_000;
    private static final int[] CYCLES = {1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20};

    private RunSimulation() {}

    public static void main(String[] args) {
        List<double[][]> runs = IntStream.range(0, RUNS).parallel().mapToObj(RunSimulation::play).toList();
        System.out.println(RUNS + " bot Runs, average per Cycle");
        System.out.println("Cycle  Tier  DP used  Limit  Ships  2-star  3-star  Runs with a 3-star  Capitals  Most ships");
        for (int c = 0; c < CYCLES.length; c++) {
            double[] sum = new double[8];
            double most = 0;
            for (double[][] r : runs) {
                for (int k = 0; k < sum.length; k++) sum[k] += r[c][k];
                most = Math.max(most, r[c][3]);
            }
            for (int k = 0; k < sum.length; k++) sum[k] /= RUNS;
            System.out.printf(Locale.ROOT, "%5d %5.1f %8.1f %6.1f %6.1f %7.2f %7.2f %18.1f%% %9.2f %11.0f%n", CYCLES[c],
                    sum[0], sum[1], sum[2], sum[3], sum[4], sum[5], 100 * sum[6], sum[7], most);
        }
    }

    private static double[][] play(int seed) {
        BotPlayer bot = FleetCheckTest.bot(seed);
        double[][] out = new double[CYCLES.length][];
        for (int i = 0; i < CYCLES.length; i++) {
            Shop shop = bot.playTo(CYCLES[i]);
            List<RunShip> fleet = shop.active();
            long two = fleet.stream().filter(s -> s.stars == 2).count();
            long three = fleet.stream().filter(s -> s.stars == 3).count();
            long capitals = fleet.stream().filter(s -> shop.info(s.hullId).dp >= 35).count();
            out[i] = new double[] {shop.tier(), shop.activeDp(), shop.dpLimit(), fleet.size(), two, three,
                    three > 0 ? 1 : 0, capitals};
        }
        return out;
    }
}
