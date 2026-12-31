package com.ghostcorearena.rules;

/** Credits paid when a Run ends, however it ends. */
public final class Payout {
    private static final int MIN_WINS = 3;
    private static final int PER_WIN = 5000;

    private Payout() {}

    /** Endless wins count too. */
    public static int credits(int wins) {
        return wins < MIN_WINS ? 0 : wins * PER_WIN;
    }
}
