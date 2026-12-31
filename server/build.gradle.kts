plugins {
    kotlin("jvm") version "2.5.0"
    kotlin("plugin.serialization") version "2.5.0"
    application
}

dependencies {
    implementation(project(":rules"))
    implementation("io.ktor:ktor-server-netty:3.6.3")
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.13.0")
    implementation("org.xerial:sqlite-jdbc:3.55.0.0")
    runtimeOnly("ch.qos.logback:logback-classic:1.6.10")
    testImplementation(kotlin("test-junit5"))
    testImplementation("io.ktor:ktor-server-test-host:3.6.3")
}

kotlin {
    jvmToolchain(25)
    compilerOptions { allWarningsAsErrors = true }
}

application {
    mainClass = "com.ghostcorearena.server.MainKt"
    // Small enough for a VPS with 1 GB. SQLite loads a native library, hence the last one.
    applicationDefaultJvmArgs = listOf("-Xmx192m", "-XX:+UseSerialGC", "-XX:MaxDirectMemorySize=64m", "--enable-native-access=ALL-UNNAMED")
}

// The vanilla hull facts of the rules' own tests.
sourceSets.test { resources.srcDir("../test/data") }

tasks.test {
    useJUnitPlatform()
    jvmArgs("--enable-native-access=ALL-UNNAMED")
    testLogging { exceptionFormat = org.gradle.api.tasks.testing.logging.TestExceptionFormat.FULL }
}
