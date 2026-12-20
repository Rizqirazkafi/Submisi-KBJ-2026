-- Deterministic seed: the same rows in every database region.
-- ROWS must match SEED_ROWS in lib/chain.ts.
-- Links use (i * prime) % ROWS + 1 so each chain walks through different rows.

\set rows 1000

insert into users
select i, 'user-' || lpad(i::text, 6, '0'), (i * 7) % :rows + 1
from generate_series(1, :rows) as i;

insert into orders
select i, 'order-' || lpad(i::text, 6, '0'), (i * 3) % :rows + 1, (i * 11) % :rows + 1
from generate_series(1, :rows) as i;

insert into order_items
select i, 'item-' || lpad(i::text, 6, '0'), (i * 13) % :rows + 1, (i * 17) % :rows + 1
from generate_series(1, :rows) as i;

insert into products
select i, 'product-' || lpad(i::text, 6, '0'), (i * 19) % :rows + 1
from generate_series(1, :rows) as i;

insert into sellers
select i, 'seller-' || lpad(i::text, 6, '0'), (i * 23) % :rows + 1
from generate_series(1, :rows) as i;

insert into reviews
select i, (i * 29) % :rows + 1, rpad('review-' || lpad(i::text, 6, '0') || ' ', 200, 'lorem ipsum ')
from generate_series(1, :rows) as i;

analyze;
