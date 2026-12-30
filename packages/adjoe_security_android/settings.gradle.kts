pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories { google(); mavenCentral() }
    versionCatalogs {
        create("compat") {
            from(files(providers.gradleProperty("adjoeCompat").orNull ?: "compat.versions.toml"))
        }
    }
}
rootProject.name = "adjoe_security_android"
