import { Route, Routes } from "react-router-dom";
import { DocumentDrawerProvider } from "./components/DocumentDrawer";
import { Layout } from "./components/Layout";
import Assistant from "./pages/Assistant";
import CustomerStories from "./pages/CustomerStories";
import DataSources from "./pages/DataSources";
import EnterpriseSearch from "./pages/EnterpriseSearch";
import Evals from "./pages/Evals";
import Home from "./pages/Home";
import KnowledgeHub from "./pages/KnowledgeHub";
import Observability from "./pages/Observability";
import Playground from "./pages/Playground";

export default function App() {
  return (
    <DocumentDrawerProvider>
      <Layout>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/assistant" element={<Assistant />} />
          <Route path="/knowledge" element={<KnowledgeHub />} />
          <Route path="/stories" element={<CustomerStories />} />
          <Route path="/sources" element={<DataSources />} />
          <Route path="/search" element={<EnterpriseSearch />} />
          <Route path="/playground" element={<Playground />} />
          <Route path="/observability" element={<Observability />} />
          <Route path="/admin" element={<Observability />} />
          <Route path="/evals" element={<Evals />} />
          <Route path="*" element={<Home />} />
        </Routes>
      </Layout>
    </DocumentDrawerProvider>
  );
}
