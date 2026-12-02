import { Compass } from 'lucide-react';
import { Link } from 'react-router';
import { EmptyState } from '@/components/feedback/states';
import { Button } from '@/components/ui/button';

export default function NotFoundPage() {
  return (
    <div className="mx-auto max-w-lg p-6">
      <EmptyState
        icon={Compass}
        title="Page not found"
        description="The page you are looking for does not exist or has moved."
        action={
          <Button asChild>
            <Link to="/app">Go home</Link>
          </Button>
        }
      />
    </div>
  );
}

export function ComingSoonPage({ title }: { title: string }) {
  return (
    <EmptyState
      title={title}
      description="This section is being built and will be available shortly."
      action={
        <Button asChild variant="outline">
          <Link to="/app">Back to home</Link>
        </Button>
      }
    />
  );
}
