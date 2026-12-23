-- Six tables chained by id: users -> orders -> order_items -> products -> sellers -> reviews.
-- Query k reads the id that query k-1 returned (see lib/chain.ts).
-- Every value has a fixed width so the rendered HTML has the same size for every n.

drop table if exists reviews, sellers, products, order_items, orders, users;

create table users       (id int primary key, name  text not null, last_order_id int not null);
create table orders      (id int primary key, label text not null, user_id int not null, last_item_id int not null);
create table order_items (id int primary key, label text not null, order_id int not null, product_id int not null);
create table products    (id int primary key, name  text not null, seller_id int not null);
create table sellers     (id int primary key, name  text not null, top_review_id int not null);
create table reviews     (id int primary key, seller_id int not null, body text not null);
