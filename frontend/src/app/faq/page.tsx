import { Panel } from "@/components/ui/panel";
const faqs = [
  {
    question: "What is CitiSetu?",
    answer:
      "CitiSetu is an AI-powered civic issue reporting platform that connects citizens with government departments. It enables people to report issues, track their progress, and receive transparent updates until resolution.",
  },
  {
    question: "How does Smart Duplicate Merge work?",
    answer:
      "Instead of creating multiple reports for the same issue, CitiSetu uses AI to detect similar complaints based on location, images, descriptions, and categories. Citizens can support an existing issue or contribute additional evidence, reducing duplicate workload for authorities.",
  },
  {
    question: "How does AI help in issue reporting?",
    answer:
      "Gemini AI analyzes uploaded photos, videos, and descriptions to automatically categorize issues, estimate severity, detect emergencies, generate summaries, and recommend the appropriate government department for faster action.",
  },
  {
    question: "How are emergency issues handled?",
    answer:
      "If AI identifies a life-threatening or critical public safety issue, it is immediately flagged as high priority, routed to the emergency queue, and relevant emergency contact information is shown to the citizen.",
  },
  {
    question: "Can I track my complaint after reporting it?",
    answer:
      "Yes. Every complaint receives a unique tracking ID. Citizens can monitor its status, receive notifications about progress, view department updates, and provide feedback after the issue is resolved.",
  },
  {
    question: "How do government departments benefit?",
    answer:
      "Departments receive AI-prioritized issue queues, duplicate-free reports, location intelligence, analytics dashboards, and real-time notifications, helping officers respond more efficiently and reduce manual effort.",
  },
  {
    question: "How does CitiSetu improve transparency?",
    answer:
      "Every action—from issue creation and assignment to resolution and citizen feedback—is recorded and visible to the appropriate stakeholders, ensuring accountability throughout the complaint lifecycle.",
  },
  {
    question: "Can citizens contribute to existing issues?",
    answer:
      "Yes. Citizens can support existing complaints by adding additional photos, videos, comments, or confirmations, helping departments better understand the issue without creating duplicate reports.",
  },
  {
    question: "What technologies power CitiSetu?",
    answer:
      "CitiSetu is built using Next.js, FastAPI, Supabase, PostgreSQL, Redis, Gemini AI, and modern cloud technologies to deliver a scalable, real-time civic engagement platform.",
  },
  {
    question: "Who can use CitiSetu?",
    answer:
      "The platform is designed for citizens, municipal departments, city administrators, and emergency response teams, creating a single digital ecosystem for efficient civic issue management.",
  },
];

export default function FaqPage() {
  return (
    <div className="space-y-10">
      <h1 className="text-4xl font-semibold text-civic-ink">Frequently Asked Questions</h1>
      <Panel>
        <div className="space-y-8">
          {faqs.map((faq) => (  
            <div key={faq.question}>
              <p className="font-semibold text-civic-ink">{faq.question}</p>
              <p className="mt-2 text-civic-slate">{faq.answer}</p>
            </div>
          ))}
        </div>
      </Panel>
    </div>
  );
}
