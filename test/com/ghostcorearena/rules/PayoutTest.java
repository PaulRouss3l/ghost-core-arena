package com.ghostcorearena.rules;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class PayoutTest {
    @Test
    void paysFromTheThirdWin() {
        int[][] expected = {{0, 0}, {2, 0}, {3, 15000}, {9, 45000}, {10, 50000}, {14, 70000}};
        for (int[] e : expected) assertEquals(e[1], Payout.credits(e[0]), e[0] + " wins");
    }
}
