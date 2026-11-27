import { BrowserRouter } from "react-router"
import "@/app/styles/index.css"
import { AppRoutes } from "@/app/router"
import { Toaster } from "@/shared/ui/toast"

export function App() {
  return (
    <BrowserRouter>
      <Toaster />
      <AppRoutes />
    </BrowserRouter>
  )
}
