import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { foodsApi } from '@/lib/api/endpoints';
import { qk } from '@/lib/api/queryKeys';
import { cn } from '@/lib/utils';

/** Default pictures, most specific first: the dish decides, then its category. */
const BY_NAME: [RegExp, string][] = [
  [/smoothie|lassi|shake|buttermilk|chaas/, '🥤'],
  [/chai|tea|coffee/, '☕'],
  [/biryani|pulao|rice|khichdi/, '🍚'],
  [/oats|porridge|poha|upma|kheer/, '🥣'],
  [/paratha|roti|naan|chilla|dosa|chapati/, '🫓'],
  [/dal\b|sambar|kadhi|rajma|chole/, '🍲'],
  [/salad|chaat|sprouts/, '🥗'],
  [/egg|omelette/, '🍳'],
  [/chicken/, '🍗'],
  [/mutton/, '🍖'],
  [/prawn/, '🍤'],
  [/fish/, '🐟'],
  [/paneer|curry|masala|bhurji|matar/, '🍛'],
  [/banana/, '🍌'],
  [/apple/, '🍎'],
  [/mango/, '🥭'],
  [/tomato/, '🍅'],
  [/potato|aloo/, '🥔'],
  [/spinach|palak|cabbage/, '🥬'],
  [/onion/, '🧅'],
  [/peanut|cashew|almond|chikki/, '🥜'],
  [/milk/, '🥛'],
  [/curd|ghee/, '🥣'],
  [/bread|pav/, '🍞'],
  [/biscuit/, '🍪'],
  [/samosa|pakora|vada|idli|dhokla/, '🥟'],
];
const BY_CATEGORY: Record<string, string> = {
  beverage: '🥤',
  bread: '🫓',
  breakfast: '🥣',
  curry: '🍛',
  dairy: '🥛',
  dal: '🍲',
  fruit: '🍎',
  ingredient: '🫙',
  protein: '🍳',
  rice: '🍚',
  salad: '🥗',
  snack: '🥟',
  sweet: '🍮',
  vegetable: '🥬',
};

export function defaultPicture(name: string, category?: string | null): string {
  const lower = name.toLowerCase();
  return BY_NAME.find(([re]) => re.test(lower))?.[1] ?? BY_CATEGORY[category ?? ''] ?? '🍽️';
}

interface Props {
  kind: 'foods' | 'recipes';
  id: string | null;
  name: string;
  category?: string | null;
  /** Show the photographer and licence (needed wherever the photo is shown large). */
  credit?: boolean;
  className?: string;
}

/** A live photo of the food, or a related default picture until (or unless) one is found. */
export function FoodImage({ kind, id, name, category, credit, className }: Props) {
  const [broken, setBroken] = useState<string | null>(null);
  const q = useQuery({
    queryKey: qk.foodImage(kind, id ?? ''),
    queryFn: () => foodsApi.image(kind, id!),
    enabled: Boolean(id),
    staleTime: 60 * 60 * 1000,
    retry: false,
    refetchInterval: (query) => (query.state.data?.retry && query.state.dataUpdateCount < 5 ? 30_000 : false),
  });
  const found = q.data?.image;
  const image = found && found.url !== broken ? found : null;
  const source = image && `Photo: ${image.author}, ${image.licence} (via Openverse)`;
  const picture = (
    <div className={cn('relative grid place-items-center overflow-hidden bg-gradient-to-br from-amber-200 via-orange-300 to-rose-400 dark:from-amber-700 dark:via-orange-800 dark:to-rose-900', className)} title={source || undefined}>
      <span aria-hidden className="grid size-4/5 max-h-28 max-w-28 place-items-center rounded-full bg-white/80 text-3xl shadow-lg">
        {defaultPicture(name, category)}
      </span>
      {image && (
        <img
          src={image.url}
          alt={q.data?.similar ? `Food similar to ${name}` : name}
          loading="lazy"
          referrerPolicy="no-referrer"
          onError={() => setBroken(image.url)}
          className="absolute inset-0 size-full object-cover"
        />
      )}
      {image && q.data?.similar && (
        <span className="absolute bottom-0 left-0 rounded-tr bg-black/70 px-1 text-[10px] text-white">Similar</span>
      )}
    </div>
  );
  if (!credit) return picture;
  return (
    <figure>
      {picture}
      {image && (
        <figcaption className="mt-1 text-xs text-muted-foreground">
          <a href={image.source_url} target="_blank" rel="noreferrer" className="hover:underline">
            {source}
          </a>
          . {q.data?.similar ? 'This shows a similar food' : 'Example photo'}; your dish may look different and have other ingredients.
        </figcaption>
      )}
    </figure>
  );
}
