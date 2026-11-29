// JSR223 post-processor for search_load.jmx: the JMeter version of validate_response() in ../cache_compare.py.
// It marks a sample failed unless the response is a well-formed search answer whose cache metadata agrees with the
// X-Cache header and with the mode under test, and it records three sample variables for the results file:
//   cache     meta.cache      (HIT / MISS / BYPASS)
//   strategy  meta.strategy   (cached / mysql_indexed / mysql_no_index)
//   digest    SHA-256 of the answer without trace_id and the per-request meta fields (cache, strategy, took_ms),
//             so the runner can prove every response for one workload was identical, in every mode.
// Properties read: mode = uncached | noindex | cached (default uncached).
import groovy.json.JsonOutput
import groovy.json.JsonSlurper
import java.security.MessageDigest
import org.apache.jmeter.assertions.AssertionResult

def canonical(Object value) {
    if (value instanceof Map) {
        def sorted = new TreeMap()
        value.each { k, v -> sorted.put(k.toString(), canonical(v)) }
        return sorted
    }
    if (value instanceof List) {
        return value.collect { canonical(it) }
    }
    return value
}

def mode = props.getProperty("mode", "uncached")
String problem = null
String cache = ""
String strategy = ""
String digest = ""

try {
    if (prev.getResponseCode() != "200") {
        problem = "HTTP " + prev.getResponseCode()
    } else {
        def payload = new JsonSlurper().parseText(prev.getResponseDataAsString())
        def page = payload instanceof Map ? payload.get("page") : null
        def meta = payload instanceof Map ? payload.get("meta") : null
        if (!(payload instanceof Map) || !(payload.get("data") instanceof List)) {
            problem = "invalid response shape"
        } else if (!(page instanceof Map) || ["page", "page_size", "total"].any { !(page.get(it) instanceof Integer) }) {
            problem = "invalid page shape"
        } else if (page.get("page") < 1 || page.get("page_size") < 1 || page.get("page_size") > 50 || page.get("total") < 0) {
            problem = "invalid page shape"
        } else if (payload.get("data").size() > page.get("page_size") ||
                payload.get("data").any { !(it instanceof Map) || !(it.get("property_id") instanceof String) }) {
            problem = "invalid search row shape"
        } else if (!(meta instanceof Map)) {
            problem = "cache metadata missing"
        } else {
            cache = String.valueOf(meta.get("cache"))
            strategy = String.valueOf(meta.get("strategy"))
            def header = (prev.getResponseHeaders() =~ /(?im)^x-cache:\s*(\S+)/)
            def xCache = header.find() ? header.group(1) : ""
            def allowed = [HIT: ["cached"], MISS: ["cached", "mysql_indexed"], BYPASS: ["mysql_indexed", "mysql_no_index"]]
            if (!allowed.containsKey(cache) || xCache != cache) {
                problem = "cache metadata missing or X-Cache disagrees"
            } else if (!allowed.get(cache).contains(strategy)) {
                problem = "cache strategy disagrees"
            } else if (mode == "uncached" && !(cache == "BYPASS" && strategy == "mysql_indexed")) {
                problem = "uncached endpoint did not prove BYPASS/mysql_indexed"
            } else if (mode == "noindex" && !(cache == "BYPASS" && strategy == "mysql_no_index")) {
                problem = "no-index endpoint did not prove BYPASS/mysql_no_index (start it with SEARCH_IGNORE_INDEXES=1)"
            } else if (mode == "cached" && cache == "BYPASS") {
                problem = "blocked_on_us15: cached endpoint returned BYPASS"
            } else {
                def answer = new LinkedHashMap(payload)
                answer.remove("trace_id")
                def kept = new LinkedHashMap(meta)
                ["cache", "strategy", "took_ms"].each { kept.remove(it) }
                answer.remove("meta")
                if (!kept.isEmpty()) {
                    answer.put("meta", kept)
                }
                def bytes = MessageDigest.getInstance("SHA-256")
                        .digest(JsonOutput.toJson(canonical(answer)).getBytes("UTF-8"))
                digest = bytes.collect { String.format("%02x", it) }.join()
            }
        }
    }
} catch (Exception e) {
    problem = "unreadable response: " + e.getClass().getSimpleName()
}

vars.put("cache", cache)
vars.put("strategy", strategy)
vars.put("digest", digest)

if (problem != null) {
    def result = new AssertionResult("search validation")
    result.setFailure(true)
    result.setFailureMessage(problem)
    prev.addAssertionResult(result)
    prev.setSuccessful(false)
}
