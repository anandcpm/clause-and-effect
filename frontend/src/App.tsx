import { Route, Routes } from "react-router-dom";
import { DocumentDrawerProvider } from "./components/DocumentDrawer";
import { Layout } from "./components/Layout";
import Assistant from "./pages/Assistant";
import ComingSoon from "./pages/ComingSoon";
import CustomerStories from "./pages/CustomerStories";
import DataSources from "./pages/DataSources";
import EnterpriseSearch from "./pages/EnterpriseSearch";
import Home from "./pages/Home";
import KnowledgeHub from "./pages/KnowledgeHub";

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
          <Route path="/playground" element={<ComingSoon page="playground" />} />
          <Route path="/admin" element={<ComingSoon page="admin" />} />
          <Route path="*" element={<Home />} />
        </Routes>
      </Layout>
    </DocumentDrawerProvider>
  );
}
