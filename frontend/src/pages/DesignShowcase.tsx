import { Heart, Plus } from "lucide-react";
import { useState } from "react";
import { generatedPhoto } from "../lib/photo";
import {
  AGENT_SPECS,
  Button,
  CategoryTab,
  EmptyState,
  ErrorState,
  FilterChip,
  IconButton,
  PropertyCard,
  PropertyCardSkeleton,
  Price,
  RESERVATION_SPECS,
  Rating,
  StatusPill,
  TextField,
  type AgentStatus,
  type ReservationStatus,
} from "../ui";
import { BarChartCard, FunnelCard, LineChartCard, SegmentedBarCard } from "../ui/charts";

const SWATCHES: ReadonlyArray<{ name: string; token: string; hex: string; note: string }> = [
  { name: "Ink", token: "ink", hex: "#111827", note: "text 17.7:1" },
  { name: "Ink 2", token: "ink-2", hex: "#4B5563", note: "text 7.6:1" },
  { name: "Ink 3", token: "ink-3", hex: "#6B7280", note: "muted text 4.8:1" },
  { name: "Accent", token: "accent", hex: "#C8102E", note: "5.9:1, white on it 5.9:1" },
  { name: "Accent hover", token: "accent-hover", hex: "#A50E25", note: "white on it 7.8:1" },
  { name: "Input border", token: "line-input", hex: "#6B7280", note: "UI 4.8:1 (min 3:1)" },
  { name: "Focus ring", token: "focus", hex: "#1D4ED8", note: "6.7:1" },
];

const CATEGORIES = ["apartment", "house", "cabin", "loft", "villa"] as const;

// Demo photos for the card carousel: generated locally, no downloads.
const DEMO_PHOTOS = ["property-demo-1", "property-demo-2", "property-demo-3"].map((id, i) => ({
  url: generatedPhoto(id),
  alt_text: `Demo photo ${i + 1} of 3`,
}));

const RESERVATION_ORDER = Object.keys(RESERVATION_SPECS) as ReservationStatus[];
const AGENT_ORDER = Object.keys(AGENT_SPECS) as AgentStatus[];

const SAMPLE = [
  { id: "property-demo-1", title: "Sunny 1BR near Santana Row", city: "San Jose", state: "CA", category: "Apartment - 3 guests", nightlyPrice: 189, rating: 4.7, reviewCount: 63, availabilityText: "Available Dec 2-4" },
  { id: "property-demo-2", title: "Quiet garden cottage with a very long title that must wrap without breaking the card layout", city: "Santa Cruz", state: "CA", category: "Cabin - 4 guests", nightlyPrice: 142.5, rating: 4.9, reviewCount: 12 },
  { id: "property-demo-3", title: "Brand-new downtown loft", city: "Oakland", state: "CA", category: "Loft - 2 guests", nightlyPrice: 210, rating: 0, reviewCount: 0 },
] as const;

function Section({ id, title, children }: { id: string; title: string; children: React.ReactNode }) {
  return (
    <section aria-labelledby={id} className="flex flex-col gap-5 border-t border-line pt-8">
      <h2 id={id} className="text-h2 font-semibold">
        {title}
      </h2>
      {children}
    </section>
  );
}

export function DesignShowcase() {
  const [chips, setChips] = useState({ kitchen: true, parking: false, budget: false });
  const [saved, setSaved] = useState<Record<string, boolean>>({ "property-demo-1": true });
  const [category, setCategory] = useState("cabin");
  const [email, setEmail] = useState("not-an-email");
  const [loading, setLoading] = useState(false);

  const emailError = email.includes("@") ? undefined : "Enter an email address like name@example.com";

  return (
    <div className="flex flex-col gap-10">
      <header className="flex flex-col gap-2">
        <h1 className="text-display font-semibold">Design system</h1>
        <p className="max-w-2xl text-body text-ink-2">
          Every reusable component in every state. Internal page for the team: it is the review and test target for REQ-UI-01 and
          REQ-UI-10.
        </p>
      </header>

      <Section id="tokens" title="Tokens">
        <ul className="grid grid-cols-2 gap-3 md:grid-cols-4">
          {SWATCHES.map((s) => (
            <li key={s.token} className="flex flex-col gap-2">
              <div className="h-14 rounded-md border border-line" style={{ background: s.hex }} aria-hidden="true" />
              <div>
                <p className="text-small font-medium">{s.name}</p>
                <p className="text-caption text-ink-3">
                  {s.hex} - {s.note}
                </p>
              </div>
            </li>
          ))}
        </ul>
        <div className="flex flex-col gap-1">
          <p className="text-display font-semibold">Display 32/40</p>
          <p className="text-h1 font-semibold">Heading 1 28/36</p>
          <p className="text-h2 font-semibold">Heading 2 22/28</p>
          <p className="text-h3 font-semibold">Heading 3 18/24</p>
          <p className="text-body">Body 16/24 - the quick brown fox jumps over the lazy dog</p>
          <p className="text-small">Small 14/20</p>
          <p className="text-caption">Caption 12/16</p>
        </div>
        <div className="flex flex-wrap items-center gap-4">
          {(["rounded-sm", "rounded-md", "rounded-lg", "rounded-xl", "rounded-full"] as const).map((r) => (
            <div key={r} className={`flex h-16 w-24 items-center justify-center border border-line-input bg-surface-muted text-caption ${r}`}>
              {r}
            </div>
          ))}
          {(["shadow-sm", "shadow-md", "shadow-lg"] as const).map((s) => (
            <div key={s} className={`flex h-16 w-24 items-center justify-center rounded-md bg-surface text-caption ${s}`}>
              {s}
            </div>
          ))}
        </div>
      </Section>

      <Section id="buttons" title="Buttons">
        <div className="flex flex-wrap items-center gap-3">
          <Button>Primary</Button>
          <Button variant="secondary">Secondary</Button>
          <Button variant="ghost">Ghost</Button>
          <Button variant="danger">Danger</Button>
          <Button disabled>Disabled</Button>
          <Button loading={loading} onClick={() => { setLoading(true); setTimeout(() => setLoading(false), 1500); }}>
            {loading ? "Sending" : "Click to load"}
          </Button>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <Button size="sm">Small</Button>
          <Button size="md">Medium</Button>
          <Button size="lg">Large</Button>
          <IconButton label="Add item">
            <Plus className="size-5" />
          </IconButton>
          <IconButton label="Save">
            <Heart className="size-5" />
          </IconButton>
        </div>
      </Section>

      <Section id="inputs" title="Inputs">
        <div className="grid max-w-3xl gap-5 md:grid-cols-2">
          <TextField label="Where" placeholder="Search destinations" hint="City or neighbourhood" />
          <TextField label="Email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} error={emailError} />
          <TextField label="Disabled field" disabled defaultValue="Can't edit" />
        </div>
      </Section>

      <Section id="chips" title="Filter chips">
        <div className="flex flex-wrap gap-2" role="group" aria-label="Example filters">
          <FilterChip pressed={chips.kitchen} onPressedChange={(v) => setChips({ ...chips, kitchen: v })}>With kitchen</FilterChip>
          <FilterChip pressed={chips.parking} onPressedChange={(v) => setChips({ ...chips, parking: v })}>With parking</FilterChip>
          <FilterChip pressed={chips.budget} onPressedChange={(v) => setChips({ ...chips, budget: v })}>Under $250</FilterChip>
        </div>
      </Section>

      <Section id="categories" title="Category strip">
        <div className="-mx-1 flex gap-4 overflow-x-auto border-b border-line px-1 sm:gap-6" role="group" aria-label="Example categories">
          <CategoryTab category="all" pressed={category === ""} onPressedChange={() => setCategory("")}>All stays</CategoryTab>
          {CATEGORIES.map((c) => (
            <CategoryTab key={c} category={c} pressed={category === c} onPressedChange={(on) => setCategory(on ? c : "")}>
              {c[0].toUpperCase() + c.slice(1)}
            </CategoryTab>
          ))}
        </div>
      </Section>

      <Section id="status" title="Status pills">
        <div className="flex flex-wrap gap-4">
          {RESERVATION_ORDER.map((s) => (
            <StatusPill key={s} kind="reservation" status={s} showHelper />
          ))}
        </div>
        <div className="flex flex-wrap gap-4">
          {AGENT_ORDER.map((s) => (
            <StatusPill key={s} kind="agent" status={s} />
          ))}
        </div>
      </Section>

      <Section id="rating-price" title="Rating and price">
        <div className="flex flex-wrap items-center gap-6">
          <Rating value={4.7} count={63} />
          <Rating value={5} count={1} />
          <Rating value={0} count={0} />
          <Price amount={189} />
          <Price amount={142.5} />
          <Price amount={431.25} unit="total" />
        </div>
      </Section>

      <Section id="cards" title="Property cards">
        <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {SAMPLE.map((p) => (
            <PropertyCard
              key={p.id}
              {...p}
              images={p.id === "property-demo-1" ? DEMO_PHOTOS : undefined}
              href={`/property/${p.id}`}
              saved={!!saved[p.id]}
              onToggleSave={(id, next) => setSaved((s) => ({ ...s, [id]: next }))}
            />
          ))}
          <PropertyCardSkeleton />
        </div>
      </Section>

      <Section id="charts" title="Charts">
        <div className="grid gap-4 lg:grid-cols-2">
          <BarChartCard
            title="Bookings, last 7 days"
            categoryLabel="Day"
            categories={["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]}
            series={[{ name: "Bookings", values: [12, 18, 9, 22, 31, 44, 27] }]}
          />
          <BarChartCard
            title="Requests by outcome"
            description="Sample data for the design page"
            categoryLabel="City"
            categories={["San Jose", "Oakland", "Santa Cruz", "Palo Alto"]}
            series={[
              { name: "Approved", values: [40, 26, 15, 21] },
              { name: "Declined", values: [6, 9, 3, 4] },
              { name: "Cancelled", values: [3, 2, 5, 1] },
            ]}
          />
          <LineChartCard
            title="Revenue, last 14 days"
            categories={["Nov 1", "Nov 2", "Nov 3", "Nov 4", "Nov 5", "Nov 6", "Nov 7", "Nov 8", "Nov 9", "Nov 10", "Nov 11", "Nov 12", "Nov 13", "Nov 14"]}
            series={[{ name: "Revenue", values: [820, 940, 760, 1210, 1480, 1960, 1700, 900, 1050, 980, 1330, 1620, 2240, 2010] }]}
            valueFormat={(n) => `$${n.toLocaleString("en-US")}`}
            area
          />
          <LineChartCard
            title="Search latency by strategy"
            description="Sample data: p95 in milliseconds"
            categories={["10", "25", "50", "100"]}
            categoryLabel="Concurrent users"
            series={[
              { name: "MySQL indexed", values: [18, 24, 41, 88] },
              { name: "Redis cached", values: [4, 5, 7, 12], colorIndex: 1 },
            ]}
          />
          <FunnelCard
            title="Views to bookings, last 30 days"
            stages={[
              { name: "Views", value: 4820 },
              { name: "Saves", value: 1310 },
              { name: "Requests", value: 402 },
              { name: "Approved", value: 318 },
            ]}
          />
          <SegmentedBarCard
            title="Reservation status"
            partLabel="Status"
            parts={[
              { name: "Confirmed", value: 318 },
              { name: "Pending", value: 52 },
              { name: "Cancelled", value: 21 },
              { name: "Declined", value: 11 },
            ]}
          />
        </div>
      </Section>

      <Section id="states" title="Empty and error states">
        <div className="grid gap-6 md:grid-cols-2">
          <EmptyState
            title="No stays match your filters"
            description="Try a wider price range or different dates."
            action={<Button variant="secondary">Clear filters</Button>}
          />
          <ErrorState message="We couldn't load listings. Check your connection and try again." traceId="trace-1b2c3d4e-0000-4abc-9def-000000000001" onRetry={() => undefined} />
        </div>
      </Section>
    </div>
  );
}
