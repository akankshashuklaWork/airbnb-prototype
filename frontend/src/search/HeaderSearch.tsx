import { useNavigate, useSearchParams } from "react-router-dom";
import { CompactSearch } from "./CompactSearch";
import { SearchBar } from "./SearchBar";
import { preserveFilterParams } from "./filterParams";
import { readSearch, toQuery, type Search } from "./params";

export function HeaderSearch() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const value = readSearch(params);
  const go = (s: Search) => {
    const next = preserveFilterParams(new URLSearchParams(toQuery(s)), params);
    navigate({ pathname: "/", search: next.toString() ? `?${next.toString()}` : "" });
  };
  return (
    <>
      <div className="hidden lg:block"><SearchBar value={value} onSearch={go} /></div>
      <div className="lg:hidden"><CompactSearch value={value} onSearch={go} /></div>
    </>
  );
}
