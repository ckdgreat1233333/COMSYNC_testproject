
Write-File "database/02_seed.sql" @'
-- QueryPilot: sample data (safe to re-run after 01_schema.sql)

-- ---------- Customers (30) ----------
INSERT INTO customers (customer_id, full_name, email, city, created_at) VALUES
(1,  'Aarav Sharma',       'aarav.sharma@example.com',       'Mumbai',    '2024-01-12 10:15'),
(2,  'Priya Nair',         'priya.nair@example.com',         'Bangalore', '2024-01-28 14:02'),
(3,  'Rohan Mehta',        'rohan.mehta@example.com',        'Delhi',     '2024-02-03 09:40'),
(4,  'Ananya Iyer',        'ananya.iyer@example.com',        'Chennai',   '2024-02-19 17:25'),
(5,  'Vikram Singh',       'vikram.singh@example.com',       'Bangalore', '2024-03-05 11:10'),
(6,  'Sneha Reddy',        'sneha.reddy@example.com',        'Hyderabad', '2024-03-21 16:45'),
(7,  'Arjun Patel',        'arjun.patel@example.com',        'Ahmedabad', '2024-04-02 08:30'),
(8,  'Kavya Menon',        'kavya.menon@example.com',        'Kochi',     '2024-04-18 13:20'),
(9,  'Rahul Verma',        'rahul.verma@example.com',        'Pune',      '2024-05-07 19:05'),
(10, 'Isha Gupta',         'isha.gupta@example.com',         'Delhi',     '2024-05-25 12:50'),
(11, 'Karthik Rao',        'karthik.rao@example.com',        'Hyderabad', '2024-06-10 10:00'),
(12, 'Meera Joshi',        'meera.joshi@example.com',        'Mumbai',    '2024-06-29 15:35'),
(13, 'Aditya Kulkarni',    'aditya.kulkarni@example.com',    'Pune',      '2024-07-14 09:15'),
(14, 'Divya Krishnan',     'divya.krishnan@example.com',     'Bangalore', '2024-07-30 18:40'),
(15, 'Siddharth Banerjee', 'siddharth.banerjee@example.com', 'Kolkata',   '2024-08-11 11:55'),
(16, 'Pooja Desai',        'pooja.desai@example.com',        'Ahmedabad', '2024-08-27 14:30'),
(17, 'Nikhil Chopra',      'nikhil.chopra@example.com',      'Delhi',     '2024-09-08 10:45'),
(18, 'Lakshmi Narayanan',  'lakshmi.narayanan@example.com',  'Chennai',   '2024-09-22 16:10'),
(19, 'Manish Agarwal',     'manish.agarwal@example.com',     'Jaipur',    '2024-10-05 09:25'),
(20, 'Tanvi Shah',         'tanvi.shah@example.com',         'Mumbai',    '2024-10-19 13:05'),
(21, 'Harish Kumar',       'harish.kumar@example.com',       'Chennai',   '2024-11-02 17:50'),
(22, 'Neha Kapoor',        'neha.kapoor@example.com',        'Delhi',     '2024-11-16 12:20'),
(23, 'Suresh Pillai',      'suresh.pillai@example.com',      'Kochi',     '2024-11-30 08:55'),
(24, 'Rashmi Hegde',       'rashmi.hegde@example.com',       'Bangalore', '2024-12-07 15:15'),
(25, 'Yash Malhotra',      'yash.malhotra@example.com',      'Hyderabad', '2024-12-14 10:35'),
(26, 'Aditi Bhat',         'aditi.bhat@example.com',         'Pune',      '2024-12-21 19:20'),
(27, 'Gaurav Saxena',      'gaurav.saxena@example.com',      'Jaipur',    '2024-12-26 11:40'),
(28, 'Shruti Das',         'shruti.das@example.com',         'Kolkata',   '2024-12-28 14:55'),
(29, 'Varun Bhatia',       'varun.bhatia@example.com',       'Mumbai',    '2024-12-29 09:05'),
(30, 'Ritika Sen',         'ritika.sen@example.com',         'Kolkata',   '2024-12-30 16:30');

-- ---------- Products (24) ----------
INSERT INTO products (product_id, product_name, category, price, stock_quantity) VALUES
(1,  'Wireless Earbuds',          'Electronics',    2499.00,  45),
(2,  'Bluetooth Speaker',         'Electronics',    3499.00,   8),
(3,  'Smartwatch',                'Electronics',    7999.00,  22),
(4,  'Power Bank 20000mAh',       'Electronics',    1999.00,  60),
(5,  'Mechanical Keyboard',       'Electronics',    4599.00,   5),
(6,  'Air Fryer',                 'Home & Kitchen', 5499.00,  18),
(7,  'Electric Kettle',           'Home & Kitchen', 1299.00,  70),
(8,  'Non-stick Cookware Set',    'Home & Kitchen', 3299.00,  25),
(9,  'Mixer Grinder',             'Home & Kitchen', 3999.00,   7),
(10, 'Python Programming Book',   'Books',           799.00, 120),
(11, 'Data Science Handbook',     'Books',          1199.00,  85),
(12, 'Mystery Novel Collection',  'Books',           649.00, 150),
(13, 'Cotton T-Shirt',            'Clothing',        599.00, 200),
(14, 'Denim Jeans',               'Clothing',       1799.00,  90),
(15, 'Winter Jacket',             'Clothing',       3499.00,  12),
(16, 'Running Shoes',             'Sports',         3999.00,  35),
(17, 'Yoga Mat',                  'Sports',          999.00,  80),
(18, 'Dumbbell Set 10kg',         'Sports',         2799.00,   9),
(19, 'Cricket Bat',               'Sports',         2199.00,  15),
(20, 'Badminton Racket',          'Sports',         1599.00,  40),
(21, 'Face Moisturizer',          'Beauty',          549.00, 110),
(22, 'Vitamin C Serum',           'Beauty',          899.00,   6),
(23, 'Eau de Parfum',             'Beauty',         2299.00,  30),
(24, 'Hair Dryer',                'Beauty',         1899.00,  28);

-- ---------- Orders (60, spread across 2025) ----------
INSERT INTO orders (order_id, customer_id, order_date, order_status)
SELECT
    o,
    CASE WHEN o % 5 = 0 THEN ((o / 5) % 4) + 1
         ELSE ((o * 7) % 30) + 1 END,
    TIMESTAMP '2025-01-03 10:00' + (o - 1) * INTERVAL '6 days 3 hours',
    CASE o % 10
        WHEN 0 THEN 'cancelled'
        WHEN 6 THEN 'shipped'
        WHEN 7 THEN 'processing'
        WHEN 9 THEN 'pending'
        ELSE 'delivered'
    END
FROM generate_series(1, 60) AS o;

-- ---------- Order items (1-4 distinct products per order) ----------
INSERT INTO order_items (order_item_id, order_id, product_id, quantity, unit_price)
SELECT
    row_number() OVER (ORDER BY o.order_id, gs.n),
    o.order_id,
    p.product_id,
    1 + ((o.order_id + gs.n) % 3),
    p.price
FROM orders o
CROSS JOIN generate_series(0, 3) AS gs(n)
JOIN products p
  ON p.product_id = ((o.order_id * 7 + gs.n * 5) % 24) + 1
WHERE gs.n < 1 + (o.order_id % 4);

-- ---------- Payments (one per order; amount = sum of item totals) ----------
INSERT INTO payments (payment_id, order_id, payment_method, payment_status, amount, payment_date)
SELECT
    o.order_id,
    o.order_id,
    (ARRAY['credit_card','debit_card','upi','net_banking','cash_on_delivery'])[1 + (o.order_id % 5)],
    CASE
        WHEN o.order_status = 'pending'   THEN 'pending'
        WHEN o.order_status = 'cancelled' THEN CASE WHEN o.order_id % 20 = 0 THEN 'refunded' ELSE 'failed' END
        WHEN o.order_id % 13 = 0          THEN 'refunded'
        ELSE 'completed'
    END,
    t.total,
    o.order_date + INTERVAL '10 minutes'
FROM orders o
JOIN (
    SELECT order_id, SUM(quantity * unit_price) AS total
    FROM order_items
    GROUP BY order_id
) t ON t.order_id = o.order_id;
'@