import { Panel } from "@/components/ui/panel";

export default function AboutPage() {
  return (
    <div className="space-y-6">
      <Panel>
        <p className="text-xs font-black uppercase tracking-[0.24em] text-civic-teal">
          About CitiSetu
        </p>

        <h1 className="mt-3 text-4xl font-semibold text-civic-ink">
          Building Smarter, Faster & More Transparent Cities.
        </h1>

        <p className="mt-4 max-w-4xl text-base leading-8 text-civic-slate">
          CitiSetu is an AI-powered civic engagement platform that bridges the gap between
          citizens and government departments by making issue reporting simple, intelligent,
          and transparent. Citizens can report civic problems using photos, videos, voice,
          or location, while Gemini AI automatically categorizes complaints, detects
          duplicates, identifies emergencies, and routes every issue to the appropriate
          department.
        </p>

        <p className="mt-5 max-w-4xl text-base leading-8 text-civic-slate">
          From potholes and water leakage to streetlight failures and public safety
          concerns, CitiSetu enables faster response times through real-time tracking,
          smart prioritization, community participation, and data-driven dashboards for
          government authorities. Every complaint remains traceable from submission to
          resolution, ensuring greater accountability, operational efficiency, and public
          trust.
        </p>

        <p className="mt-5 max-w-4xl text-base leading-8 text-civic-slate">
          Our vision is to transform civic issue management into a proactive,
          technology-driven ecosystem where AI assists decision-making, citizens actively
          participate in improving their communities, and city administrations can deliver
          faster, smarter, and more transparent public services.
        </p>
      </Panel>
    </div>
  );
}
