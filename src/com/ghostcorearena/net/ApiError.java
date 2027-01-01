package com.ghostcorearena.net;

import java.util.concurrent.CompletionException;

/** Why a call to the server failed. {@link #code} is the server's own, or one of those below. */
public final class ApiError extends RuntimeException {
    private static final long serialVersionUID = 1L;

    public static final String OFFLINE = "offline";
    /** Something else answered, like the login page of a public network. */
    public static final String BAD_ANSWER = "bad_answer";
    public static final String UPDATE_REQUIRED = "update_required";
    public static final String UNKNOWN_PLAYER = "unknown_player";
    public static final String BAD_NAME = "bad_name";

    public final String code;
    /** The same call may work later. */
    public final boolean temporary;

    public ApiError(String code, boolean temporary, String message) {
        super(message);
        this.code = code;
        this.temporary = temporary;
    }

    public boolean is(String code) {
        return this.code.equals(code);
    }

    /** The server must get this mod set's hulls, and the game the current numbers. */
    public boolean needsRuleset() {
        return is("old_ruleset") || is("unknown_ruleset");
    }

    /** True when no call at all can work, whatever it is about. */
    public boolean blocksAll() {
        return temporary || is(UPDATE_REQUIRED) || is(UNKNOWN_PLAYER);
    }

    static ApiError of(Throwable t) {
        Throwable cause = t;
        while (cause instanceof CompletionException && cause.getCause() != null) cause = cause.getCause();
        return cause instanceof ApiError ? (ApiError) cause : new ApiError(OFFLINE, true, String.valueOf(cause));
    }
}
