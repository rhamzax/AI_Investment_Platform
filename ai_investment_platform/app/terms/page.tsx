import { LegalPage } from "@/components/LegalPage";

export const metadata = { title: "Terms · Agentum" };

const SECTIONS = [
  "What Agentum is, and isn’t",
  "Pretend money, not advice",
  "Your account",
  "Fair use and daily limits",
  "Your strategies",
  "Feature requests",
  "Closing your account",
  "Changes to these terms",
  "Contact",
];

export default function TermsPage() {
  return <LegalPage title="Terms of use" sections={SECTIONS} />;
}
