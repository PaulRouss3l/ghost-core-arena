// The mod's own rules, compiled from the mod's sources so that both sides always agree (ADR 0002).
plugins { `java-library` }

sourceSets.main {
    java.setSrcDirs(listOf(file("../../src")))
    java.include("com/ghostcorearena/rules/**")
}
tasks.compileJava { options.release = 17 }
