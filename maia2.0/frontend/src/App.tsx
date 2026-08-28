import { Suspense, lazy } from "react";
import { HashRouter, Routes, Route } from "react-router-dom";
import { AppProvider } from "./hooks/provider";
import { CurrentSettingsProvider } from "./hooks/ChatContextProvider";
import { ConfirmProvider } from "./hooks/ConfirmContext";
import Layout from "./components/layout";
import Redirect from "./components/redirect";
import ProtectedRoute from "./components/ProtectedRoute";
import NotFound from "./components/NotFound";
import "./App.css";
import ChatContainer from "./components/views/chat/chatContainer";
import Build from "./components/views/builder/build";
import { Security } from '@okta/okta-react';
import { oktaAuth, handleAuthError } from './components/utils';
import OktaAuth from "@okta/okta-auth-js";

function App() {
  return (
    <Security oktaAuth={oktaAuth} onAuthRequired={handleAuthError} restoreOriginalUri={function (oktaAuth: OktaAuth, originalUri: string): void | Promise<void> {
      throw new Error("Function not implemented.");
    }}>
      <HashRouter>
        <AppProvider>
          <CurrentSettingsProvider>
            <Routes>
              <Route path="/" element={<Layout />}>
                <Route
                  index
                  element={
                    <ConfirmProvider>
                      <ChatContainer />
                    </ConfirmProvider>
                  }
                />
                <Route
                  path="workflows"
                  element={<ProtectedRoute element={<Build />} />}
                />
              </Route>
              <Route path="redirect" element={<Redirect />} />
              <Route path="*" element={<NotFound />} />
            </Routes>

          </CurrentSettingsProvider>
        </AppProvider>

      </HashRouter>
    </Security>
  );
}

export default App;
