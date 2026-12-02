import { ArrowRight, Bot, ChefHat, ShieldCheck, ShoppingBag, Sparkles, Utensils } from 'lucide-react';
import { Link } from 'react-router';
import { BrandLogo } from '@/components/layout/BrandLogo';
import { ThemeToggle } from '@/components/layout/ThemeToggle';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { config } from '@/config';
import { useAuthStore } from '@/stores/auth';

const features = [
  {
    icon: Sparkles,
    title: 'Know what to eat next',
    body: 'See what you still need today and get suggestions for your next meal, based on what you have already eaten.',
  },
  {
    icon: Utensils,
    title: 'Built for Indian food',
    body: 'Log rotis, dal, katoris of sabzi and thalis in seconds — by search, by typing naturally, or by repeating a meal.',
  },
  {
    icon: ShieldCheck,
    title: 'Safety first',
    body: 'Allergies and diet rules are checked before anything is suggested. Unknown allergen data is never shown as safe.',
  },
  {
    icon: ShoppingBag,
    title: 'Order, cook or log',
    body: 'Every suggestion fits how you will actually eat: order in, cook at home with your pantry, or log something simple.',
  },
  {
    icon: ChefHat,
    title: 'Recipes that fit',
    body: 'Recipes scale to your servings, show calculated nutrition and add missing items to your grocery list.',
  },
  {
    icon: Bot,
    title: 'An assistant that explains',
    body: 'Ask questions in plain language. The assistant drafts and explains — you always confirm before anything changes.',
  },
];

export default function LandingPage() {
  const signedIn = useAuthStore((s) => Boolean(s.accessToken || s.refreshToken));
  return (
    <div className="min-h-dvh bg-gradient-to-b from-brand-50 via-background to-background dark:from-brand-900/25">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 md:px-8">
        <BrandLogo />
        <div className="flex items-center gap-1">
          <ThemeToggle />
          {signedIn ? (
            <Button asChild size="sm">
              <Link to="/app">Open app</Link>
            </Button>
          ) : (
            <>
              <Button asChild variant="ghost" size="sm">
                <Link to="/login">Log in</Link>
              </Button>
              <Button asChild size="sm" className="hidden sm:inline-flex">
                <Link to="/register">Get started</Link>
              </Button>
            </>
          )}
        </div>
      </header>

      <main id="main">
        <section className="mx-auto grid max-w-6xl items-center gap-10 px-4 pt-10 pb-16 md:grid-cols-2 md:px-8 md:pt-20">
          <div className="space-y-6">
            <p className="inline-flex items-center gap-2 rounded-full bg-accent px-3 py-1 text-xs font-medium text-accent-foreground">
              <Sparkles className="size-3.5" aria-hidden /> Your calm food companion
            </p>
            <h1 className="text-4xl font-semibold tracking-tight text-balance md:text-5xl">
              Eat well without overthinking your next meal.
            </h1>
            <p className="max-w-lg text-lg text-muted-foreground">
              {config.brandName} turns what you have eaten today, your goals, allergies and budget into simple next-meal
              choices — order, cook or log.
            </p>
            <div className="flex flex-wrap gap-3">
              <Button asChild size="lg">
                <Link to={signedIn ? '/app' : '/register'}>
                  {signedIn ? 'Go to dashboard' : 'Get started free'} <ArrowRight />
                </Link>
              </Button>
              {!signedIn && (
                <Button asChild size="lg" variant="outline">
                  <Link to="/login">I have an account</Link>
                </Button>
              )}
            </div>
          </div>

          <Card className="relative overflow-hidden p-6" aria-hidden>
            <div className="absolute -top-16 -right-16 size-48 rounded-full bg-brand-200/50 blur-3xl dark:bg-brand-700/20" />
            <p className="text-sm text-muted-foreground">Lunch · remaining today</p>
            <p className="mt-1 text-3xl font-semibold">1,140 kcal</p>
            <div className="mt-5 space-y-3">
              {[
                ['Protein', 'bg-protein', '58%'],
                ['Carbs', 'bg-carbs', '41%'],
                ['Fat', 'bg-fat', '47%'],
                ['Fibre', 'bg-fibre', '30%'],
              ].map(([name, color, w]) => (
                <div key={name}>
                  <div className="mb-1 flex justify-between text-xs text-muted-foreground">
                    <span>{name}</span>
                    <span>{w}</span>
                  </div>
                  <div className="h-2 rounded-full bg-muted">
                    <div className={`h-2 rounded-full ${color}`} style={{ width: w }} />
                  </div>
                </div>
              ))}
            </div>
            <div className="mt-6 rounded-xl border border-border bg-background/60 p-4">
              <p className="text-xs font-medium text-muted-foreground">Next meal idea</p>
              <p className="mt-1 font-medium">Rajma chawal with salad</p>
              <p className="text-sm text-muted-foreground">1 plate · 520 kcal · 19 g protein</p>
            </div>
            <p className="mt-3 text-[11px] text-muted-foreground">Illustration only</p>
          </Card>
        </section>

        <section className="mx-auto max-w-6xl px-4 pb-20 md:px-8" aria-labelledby="features-title">
          <h2 id="features-title" className="sr-only">
            Features
          </h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {features.map(({ icon: Icon, title, body }) => (
              <Card key={title} className="p-5">
                <div className="mb-3 inline-grid size-10 place-items-center rounded-xl bg-accent text-accent-foreground">
                  <Icon className="size-5" aria-hidden />
                </div>
                <h3 className="font-semibold">{title}</h3>
                <p className="mt-1 text-sm text-muted-foreground">{body}</p>
              </Card>
            ))}
          </div>
        </section>
      </main>

      <footer className="border-t border-border px-4 py-8 text-center text-xs text-muted-foreground md:px-8">
        <p className="mx-auto max-w-2xl">
          {config.brandName} is a general wellness and nutrition-tracking tool. It does not diagnose, treat or prevent any
          disease and does not replace a doctor or registered dietitian.
        </p>
      </footer>
    </div>
  );
}
