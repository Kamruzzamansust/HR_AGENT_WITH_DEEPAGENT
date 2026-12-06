import { Link } from "react-router-dom";
import EmptyState from "../components/ui/EmptyState";
import PageHeader from "../components/ui/PageHeader";

export default function NotFoundPage() {
  return (
    <div className="page">
      <PageHeader title="Page not found" />
      <EmptyState title="This page does not exist, or your role cannot open it" action={<Link className="button primary" to="/">Go to the home page</Link>} />
    </div>
  );
}
