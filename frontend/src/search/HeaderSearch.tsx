import { useNavigate, useSearchParams } from "react-router-dom";
import { CompactSearch } from "./CompactSearch";
import { SearchBar } from "./SearchBar";
import { readSearch, toQuery, type Search } from "./params";

/** The header's search: reads the current search from the page address and writes a new one to it.
 *  The segmented bar from the lg breakpoint up, the compact pill and sheet below it. */
export function HeaderSearch() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const value = readSearch(params);
  const go = (s: Search) => navigate({ pathname: "/", search: toQuery(s) });
  return (
    <>
      <div className="hidden lg:block"><SearchBar value={value} onSearch={go} /></div>
      <div className="lg:hidden"><CompactSearch value={value} onSearch={go} /></div>
    </>
  );
}
