import { BrowserRouter } from "react-router"
import "@/app/styles/index.css"
import { AppProviders } from "@/app/providers/app-providers"
import { AppRoutes } from "@/app/router"
import { Toaster } from "@/shared/ui/toast"

export function App() {
  return (
    <AppProviders>
      <BrowserRouter>
        <Toaster />
        <AppRoutes />
      </BrowserRouter>
    </AppProviders>
  )
}
