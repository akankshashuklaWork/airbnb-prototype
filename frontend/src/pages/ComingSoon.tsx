import { EmptyState } from "../ui";

export function ComingSoon({ title, story }: { title: string; story: string }) {
  return (
    <section>
      <h1 className="text-h2 font-semibold">{title}</h1>
      <EmptyState className="mt-6" title="Coming soon" description={`This page arrives with ${story}.`} />
    </section>
  );
}
