import '../fitting.dart';

/// Display names and artwork only. The signed-in device supplies availability.
enum Occasion {
  formal(
    'Formal',
    ['Formal Shirt', 'Formal Trousers', 'Blazer', 'Waistcoat', 'Suit'],
    [
      'Office Shirt',
      'Tailored Trousers',
      'Blazer',
      'Pantsuit',
      'Office Kurta',
      'Office Saree',
    ],
  ),
  traditional_festive(
    'Traditional & Festive',
    [
      'Kurta',
      'Pajama',
      'Kurta-Pajama Set',
      'Dhoti',
      'Nehru Jacket',
      'Pathani Suit',
    ],
    [
      'Saree',
      'Blouse',
      'Kurta',
      'Salwar',
      'Dupatta',
      'Salwar Kameez Set',
      'Anarkali',
      'Sharara Set',
    ],
  ),
  casual_outing(
    'Casual & Outing',
    [
      'T-shirt',
      'Casual Shirt',
      'Jeans',
      'Chinos',
      'Cargo Pants',
      'Shorts',
      'Hoodie',
    ],
    [
      'Top',
      'T-shirt',
      'Jeans',
      'Casual Dress',
      'Co-ord Set',
      'Skirt',
      'Casual Kurti',
    ],
  ),
  party_wedding(
    'Party & Wedding',
    ['Party Shirt', 'Evening Suit', 'Sherwani', 'Achkan', 'Bandhgala Suit'],
    [
      'Party Dress',
      'Evening Gown',
      'Lehenga',
      'Choli',
      'Bridal Lehenga Set',
      'Bridal Saree',
    ],
  ),
  sports_activewear(
    'Sports & Activewear',
    [
      'Sports Jersey',
      'Training T-shirt',
      'Track Pants',
      'Gym Shorts',
      'Tracksuit',
    ],
    ['Workout Top', 'Sports Bra', 'Leggings', 'Track Pants', 'Tracksuit'],
  ),
  home_nightwear(
    'Home & Nightwear',
    ['Lounge T-shirt', 'Lounge Pants', 'Pajama Set', 'Sleep Shorts', 'Lungi'],
    ['Nighty', 'Night Suit', 'Kaftan', 'Lounge Set', 'Pajamas'],
  );

  final String label;
  final List<String> men, women;
  const Occasion(this.label, this.men, this.women);

  List<String> titles(Collection group) =>
      group == Collection.men ? men : women;

  String art(Collection group) => 'assets/collection/${group.name}-$name';

  static Occasion? fromKey(String id) => switch (id) {
    'traditional' => traditional_festive,
    _ => values.where((o) => o.name == id).firstOrNull,
  };

  int indexFor(Collection group, String type) {
    final id = type.toLowerCase().replaceAll(RegExp('[ -]'), '_');
    if (this == formal && id == 'shirt') return 0;
    if (this == formal && id == 'trousers') return 1;
    return titles(
      group,
    ).indexWhere((s) => s.toLowerCase().replaceAll(RegExp('[ -]'), '_') == id);
  }
}

extension CollectionLabel on Collection {
  String get title => this == Collection.men ? 'Men' : 'Women';
}
