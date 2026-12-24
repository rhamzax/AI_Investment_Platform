import { LegalPage } from "@/components/LegalPage";

export const metadata = { title: "Privacy · Agentum" };

const SECTIONS = [
  "What we collect",
  "Why we use it",
  "AI providers that read your ideas",
  "How long we keep it",
  "Download and delete your data",
  "Cookies",
  "Contact",
];

export default function PrivacyPage() {
  return <LegalPage title="Privacy" sections={SECTIONS} />;
}
