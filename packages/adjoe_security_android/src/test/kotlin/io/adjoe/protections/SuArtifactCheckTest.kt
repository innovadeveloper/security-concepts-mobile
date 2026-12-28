package io.adjoe.protections

import org.junit.Assert.assertEquals
import org.junit.Test

class SuArtifactCheckTest {
    private fun evaluate(vararg outcomes: PathObservation): Map<String, Any> {
        val iterator = outcomes.iterator()
        return evaluateSuPaths(outcomes.indices.map(Int::toString), { 100L }) { iterator.next() }
    }

    @Test fun absentPathsProduceClear() {
        val result = evaluate(PathObservation.ABSENT, PathObservation.ABSENT)
        assertEquals("CLEAR", result["status"])
        assertEquals("COMPLETE", result["observability"])
    }

    @Test fun deniedPathsDoNotProduceClear() {
        val result = evaluate(PathObservation.ABSENT, PathObservation.DENIED)
        assertEquals("UNAVAILABLE", result["status"])
        assertEquals("PARTIAL", result["observability"])
    }

    @Test fun foundEntrySurvivesPartialVisibility() {
        val result = evaluate(PathObservation.FOUND, PathObservation.DENIED)
        assertEquals("DETECTED", result["status"])
        assertEquals("PARTIAL", result["observability"])
    }

    @Test fun unexpectedReadFailureDoesNotProduceClear() {
        val result = evaluate(PathObservation.ABSENT, PathObservation.ERROR)
        assertEquals("ERROR", result["status"])
    }
}
