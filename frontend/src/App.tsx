import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom"
import { Home } from "@/pages/Home"
import { SignTranslate } from "@/pages/SignTranslate"
import { TranslateExperience } from "@/pages/TranslateExperience"
import { Conversation } from "@/pages/Conversation"
import { History } from "@/pages/History"
import { Profile } from "@/pages/Profile"
import { AvatarDev } from "@/pages/AvatarDev"

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/translate" element={<SignTranslate />} />
        <Route path="/avatar-demo" element={<TranslateExperience />} />
        <Route path="/avatar-dev" element={<AvatarDev />} />
        <Route path="/conversation" element={<Conversation />} />
        <Route path="/history" element={<History />} />
        <Route path="/profile" element={<Profile />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  )
}

export default App