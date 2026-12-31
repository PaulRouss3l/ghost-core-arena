package com.ghostcorearena.run;

import java.util.Random;

/** Random numbers whose state lives in the Run. Same generator as {@link Random}. */
final class SavedRandom extends Random {
    private static final long serialVersionUID = 1L;

    private final transient ArenaRun run;

    SavedRandom(ArenaRun run) {
        this.run = run;
    }

    @Override
    protected int next(int bits) {
        run.randomState = (run.randomState * 0x5DEECE66DL + 0xBL) & ((1L << 48) - 1);
        return (int) (run.randomState >>> (48 - bits));
    }
}
