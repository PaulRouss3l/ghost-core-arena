package com.ghostcorearena.rules;

import java.io.Serializable;

/** One ship for sale. Saved with the Run. */
public final class Offer implements Serializable {
    private static final long serialVersionUID = 1L;

    public String hullId;
    public boolean frozen;
}
