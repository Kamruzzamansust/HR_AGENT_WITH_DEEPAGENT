import { Link } from "react-router-dom";

export default function NotFoundPage() {
  return (
    <div className="page">
      <h2>Page not found</h2>
      <p>This page does not exist, or your role cannot open it. <Link to="/">Go to the home page</Link>.</p>
    </div>
  );
}
