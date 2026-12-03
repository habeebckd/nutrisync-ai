import { Home, ScanBarcode, Store, UtensilsCrossed } from 'lucide-react';
import { Link } from 'react-router';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

const CHOICES = [
  { to: '/app/log/text', state: { place: 'home' }, label: 'Home food', icon: Home },
  { to: '/app/log/text', state: { place: 'shop' }, label: 'Bought from a shop', icon: Store },
  { to: '/app/log/text', state: { place: 'restaurant' }, label: 'Ate at a restaurant', icon: UtensilsCrossed },
  { to: '/app/log/barcode', state: undefined, label: 'Packet (barcode)', icon: ScanBarcode },
];

export function AddFoodCard() {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Add food you ate</CardTitle>
        <p className="text-sm text-muted-foreground">You don&apos;t need to order in the app. Where was it from?</p>
      </CardHeader>
      <CardContent className="grid grid-cols-2 gap-2 lg:grid-cols-4">
        {CHOICES.map(({ to, state, label, icon: Icon }) => (
          <Button key={label} asChild variant="outline" className="h-auto min-h-11 py-2 whitespace-normal">
            <Link to={to} state={state}>
              <Icon /> {label}
            </Link>
          </Button>
        ))}
      </CardContent>
    </Card>
  );
}
