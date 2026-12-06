// MongoDB init for database `rental_mongo` — see docs/database-design.md 6.
// Idempotent: safe to run many times.
//   First start: executed automatically by the mongo container (docker-entrypoint-initdb.d).
//   Re-run by hand: make mongo-init   (docker exec rental-mongo mongosh --quiet --file /docker-entrypoint-initdb.d/001_init.js)
const rdb = db.getSiblingDB('rental_mongo');

// Create the collection if missing; otherwise update its validator (collMod) so re-runs apply schema changes.
function ensure(name, validator) {
  const exists = rdb.getCollectionNames().includes(name);
  if (!exists) {
    rdb.createCollection(name, validator ? { validator: validator, validationLevel: 'strict', validationAction: 'error' } : {});
  } else if (validator) {
    rdb.runCommand({ collMod: name, validator: validator, validationLevel: 'strict', validationAction: 'error' });
  }
  return rdb.getCollection(name);
}

// ---------------- reviews & messaging ----------------
const reviews = ensure('reviews', { $jsonSchema: {
  bsonType: 'object',
  required: ['review_id', 'reservation_id', 'property_id', 'guest_id', 'host_id', 'rating', 'review_text', 'created_datetime'],
  properties: {
    review_id:         { bsonType: 'string' },
    reservation_id:    { bsonType: 'string' },
    property_id:       { bsonType: 'string' },
    guest_id:          { bsonType: 'string' },
    host_id:           { bsonType: 'string' },
    rating:            { bsonType: 'int', minimum: 1, maximum: 5 },
    review_text:       { bsonType: 'string', maxLength: 4000 },
    created_datetime:  { bsonType: 'date' },
    response_text:     { bsonType: ['string', 'null'], maxLength: 2000 },
    response_datetime: { bsonType: ['date', 'null'] },
    categories:        { bsonType: 'object' },
    flags:             { bsonType: 'array', items: { bsonType: 'string' } }
  }
}});
reviews.createIndex({ review_id: 1 }, { unique: true });
reviews.createIndex({ reservation_id: 1 }, { unique: true });
reviews.createIndex({ property_id: 1, created_datetime: -1 });
reviews.createIndex({ host_id: 1, created_datetime: -1 });

const facts = ensure('reservation_facts');
facts.createIndex({ reservation_id: 1 }, { unique: true });

const threads = ensure('threads');
threads.createIndex({ thread_id: 1 }, { unique: true });
threads.createIndex({ 'participants.user_id': 1, last_message_at: -1 });
// For an existing database, first run messaging-service's app.migrate with writers stopped.
threads.createIndex({ guest_id: 1, host_id: 1, property_id: 1 }, { unique: true, name: 'guest_host_property' });

const messages = ensure('messages', { $jsonSchema: {
  bsonType: 'object',
  required: ['message_id', 'thread_id', 'sender_id', 'receiver_id', 'timestamp', 'message_text', 'delivery_status'],
  properties: {
    message_id:      { bsonType: 'string' },
    thread_id:       { bsonType: 'string' },
    sender_id:       { bsonType: 'string' },
    receiver_id:     { bsonType: 'string' },
    timestamp:       { bsonType: 'date' },
    message_text:    { bsonType: 'string', maxLength: 4000 },
    delivery_status: { enum: ['SENT', 'DELIVERED', 'READ'] }
  }
}});
messages.createIndex({ message_id: 1 }, { unique: true });
messages.createIndex({ thread_id: 1, timestamp: 1 });
messages.createIndex({ sender_id: 1, client_message_id: 1 }, { unique: true, partialFilterExpression: { client_message_id: { $type: 'string' } } });
messages.createIndex({ published: 1, timestamp: 1 });
// Document shapes (thread and message fields, the unique-key reasoning and the outbox flag): docs/database-design.md, next to the same indexes.

// ---------------- observability / analytics ----------------
const eventLog = ensure('event_log');                       // every Kafka message seen by analytics-logger (+ DLQ)
eventLog.createIndex({ idempotency_key: 1, topic: 1 }, { unique: true });
eventLog.createIndex({ trace_id: 1, timestamp: 1 });
eventLog.createIndex({ topic: 1, timestamp: -1 });
eventLog.createIndex({ event_type: 1, timestamp: -1 });
eventLog.createIndex({ 'payload.property_id': 1, timestamp: -1 });
eventLog.createIndex({ 'payload.host_id': 1, timestamp: -1 });
eventLog.createIndex({ 'payload.guest_id': 1, timestamp: -1 });

const stepLog = ensure('step_log');                         // service-level steps: latency, retries, errors (R-8.6)
stepLog.createIndex({ trace_id: 1, timestamp: 1 });
stepLog.createIndex({ service: 1, status: 1, timestamp: -1 });
stepLog.createIndex({ timestamp: 1 }, { expireAfterSeconds: 60 * 60 * 24 * 14 });   // 14-day TTL (timestamp must be a BSON date)

const features = ensure('property_features');               // per-property risk/quality signals read by agents
features.createIndex({ property_id: 1 }, { unique: true });
features.createIndex({ host_id: 1 });

const featureReservations = ensure('feature_reservations'); // one fact per reservation the feature builder has seen (risk signals)
featureReservations.createIndex({ reservation_id: 1 }, { unique: true });
featureReservations.createIndex({ host_id: 1 });

const featureReviews = ensure('feature_reviews');           // one fact per review: is it a cleanliness complaint (risk signals)
featureReviews.createIndex({ review_id: 1 }, { unique: true });
featureReviews.createIndex({ property_id: 1 });

// ---------------- AI ----------------
const pools = ensure('property_pools');                     // frozen candidate snapshot per AI task
pools.createIndex({ pool_id: 1 }, { unique: true });
pools.createIndex({ trace_id: 1 });

const tasks = ensure('ai_tasks');
tasks.createIndex({ task_id: 1 }, { unique: true });
tasks.createIndex({ trace_id: 1 }, { unique: true });
tasks.createIndex({ guest_id: 1, created_datetime: -1 });
tasks.createIndex({ state: 1, updated_datetime: -1 });

const plans = ensure('ai_plans');
plans.createIndex({ plan_id: 1 }, { unique: true });
plans.createIndex({ trace_id: 1 });

const debate = ensure('debate_messages');                   // every message on ai.requests / debate.round.* / ai.results (ai-recorder only)
debate.createIndex({ idempotency_key: 1 }, { unique: true });
debate.createIndex({ trace_id: 1, timestamp: 1 });
debate.createIndex({ task_id: 1, round: 1, event_type: 1 });
debate.createIndex({ event_type: 1, timestamp: -1 });

const approvals = ensure('approvals');                      // human decisions (R-7.21)
approvals.createIndex({ approval_id: 1 }, { unique: true });
approvals.createIndex({ task_id: 1 }, { unique: true });
approvals.createIndex({ decision: 1, decided_at: -1 });

const feedback = ensure('feedback');                        // feedback history (R-7.5.4)
feedback.createIndex({ trace_id: 1 });
feedback.createIndex({ decision: 1, created_datetime: -1 });

const versions = ensure('agent_versions');                  // matcher-v1, matcher-v2, ... (ACTIVE / CANDIDATE / REJECTED / ROLLED_BACK)
versions.createIndex({ version_id: 1 }, { unique: true });
versions.createIndex({ agent: 1, status: 1 });

const evalReq = ensure('eval_requests');                    // 50 benchmark requests + labels A/B/adjudicated
evalReq.createIndex({ request_id: 1 }, { unique: true });
const evalRuns = ensure('eval_runs');                       // one doc per (request, configuration)
evalRuns.createIndex({ config: 1, request_id: 1 }, { unique: true });

print('rental_mongo init OK: ' + rdb.getCollectionNames().length + ' collections');
