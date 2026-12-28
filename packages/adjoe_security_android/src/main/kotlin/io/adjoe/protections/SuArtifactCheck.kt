package io.adjoe.protections

internal enum class PathObservation { FOUND, ABSENT, DENIED, ERROR }

/** Evaluates only the configured paths. A negative result is not proof of no root. */
internal fun evaluateSuPaths(paths: List<String>, clock: () -> Long, inspect: (String) -> PathObservation): Map<String, Any> {
    val started = clock()
    val observations = paths.map(inspect)
    val found = observations.count { it == PathObservation.FOUND }
    val inaccessible = observations.count { it == PathObservation.DENIED }
    val failed = observations.count { it == PathObservation.ERROR }
    val complete = inaccessible == 0 && failed == 0
    val status = when {
        found > 0 -> "DETECTED"
        failed > 0 -> "ERROR"
        inaccessible > 0 -> "UNAVAILABLE"
        else -> "CLEAR"
    }
    val reason = when {
        found > 0 -> "ARTIFACT_PRESENT"
        failed > 0 -> "READ_FAILED"
        inaccessible > 0 -> "PERMISSION_DENIED"
        else -> "NOT_OBSERVED"
    }
    return mapOf("checkId" to "ROOT_SU_PATH", "status" to status,
        "reasonCode" to reason, "observability" to if (complete) "COMPLETE" else "PARTIAL",
        "source" to "lstat", "ruleVersion" to 1,
        "durationMs" to (clock() - started),
        "observation" to mapOf("pathsChecked" to paths.size, "entriesFound" to found,
            "inaccessible" to inaccessible, "errors" to failed))
}
