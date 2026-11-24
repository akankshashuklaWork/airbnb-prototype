import { EmptyState } from "../ui";

/** Where a menu or tab link goes before its page exists, so the link never lands on a silent redirect. */
export function ComingSoon({ title, story }: { title: string; story: string }) {
  return (
    <section>
      <h1 className="text-h2 font-semibold">{title}</h1>
      <EmptyState className="mt-6" title="Coming soon" description={`This page arrives with ${story}.`} />
    </section>
  );
}
