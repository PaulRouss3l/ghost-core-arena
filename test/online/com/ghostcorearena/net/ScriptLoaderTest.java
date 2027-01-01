package com.ghostcorearena.net;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.URI;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.TreeSet;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

import org.junit.jupiter.api.Test;

/** The game refuses some Java classes to mods, and only says so when the code that names them runs. */
class ScriptLoaderTest {
    private static final Pattern JAVA_CLASS = Pattern.compile("javax?/[a-z/]+/[A-Z][A-Za-z0-9_$]*");

    /** Refuses what the game's own loader refuses: see test/data/script_loader.txt. */
    private static final class GameLoader extends ClassLoader {
        private final List<String> rules;

        GameLoader(ClassLoader parent) {
            super(parent);
            rules = new BufferedReader(new InputStreamReader(
                    ScriptLoaderTest.class.getResourceAsStream("/script_loader.txt"), StandardCharsets.UTF_8))
                    .lines().toList();
        }

        @Override
        public Class<?> loadClass(String name, boolean resolve) throws ClassNotFoundException {
            if (!rules.contains("+" + name) && rules.stream().anyMatch(r -> ("-" + name).startsWith(r))) {
                throw new SecurityException("File access and reflection are not allowed to scripts. (" + name + ")");
            }
            return super.loadClass(name, resolve);
        }
    }

    private static URL file(String path) throws Exception {
        return new URI("file", null, path, null).toURL();
    }

    @Test
    void theModNamesNoClassThatTheGameBlocks() throws Exception {
        ClassLoader game = new GameLoader(getClass().getClassLoader());
        TreeSet<String> names = new TreeSet<>();
        try (ZipFile jar = new ZipFile("jars/GhostCoreArena.jar")) {
            for (ZipEntry e : jar.stream().filter(e -> e.getName().endsWith(".class")).toList()) {
                String bytes = new String(jar.getInputStream(e).readAllBytes(), StandardCharsets.ISO_8859_1);
                for (Matcher m = JAVA_CLASS.matcher(bytes); m.find();) names.add(m.group().replace('/', '.'));
            }
        }
        List<String> blocked = new ArrayList<>();
        assertTrue(names.contains("java.io.IOException"), "nothing was read from the jar");
        for (String name : names) {
            try {
                game.loadClass(name);
            } catch (SecurityException e) {
                blocked.add(name);
            }
        }
        assertEquals(List.of(), blocked);
    }

    /** As the game loads the mod's jar. */
    @Test
    void theNetworkCodeRunsInsideTheGamesLoader() throws Exception {
        URL[] gameJars = {file(System.getProperty("gca.game") + "/json.jar")};
        URL[] modJars = {file(System.getProperty("user.dir") + "/jars/GhostCoreArena.jar")};
        try (URLClassLoader game = new URLClassLoader(gameJars, getClass().getClassLoader().getParent());
                URLClassLoader mod = new URLClassLoader(modJars, new GameLoader(game))) {
            Object api = mod.loadClass(ArenaApi.class.getName()).getConstructor(String.class, String.class)
                    .newInstance(System.getProperty("gca.server"), "0.1.0");
            Object call = api.getClass().getMethod("createPlayer", String.class).invoke(api, "Loader");
            Object player = call.getClass().getMethod("join").invoke(call);
            assertEquals(mod, player.getClass().getClassLoader());
            player.hashCode();
        }
    }
}
