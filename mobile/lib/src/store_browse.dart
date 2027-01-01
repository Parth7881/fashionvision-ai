part of '../store_screens.dart';

class _Browse extends StatelessWidget {
  const _Browse({super.key, required this.phone});
  final StorePhone phone;

  @override
  Widget build(BuildContext context) {
    final group = phone.currentCollection!;
    final category = phone.currentCategory;
    return _paper(
      SingleChildScrollView(
        primary: false,
        child: Column(
          children: [
            _header(phone),
            if (category == null) ...[
              const SizedBox(height: 4),
              Text(group.title, style: _type(36, weight: 650, spacing: -1)),
              const SizedBox(height: 5),
              Text(
                'Pick an occasion. We’ll style you for it.',
                textAlign: TextAlign.center,
                style: _type(16, color: _muted, weight: 400),
              ),
              const SizedBox(height: 22),
              _occasions(group),
            ] else
              _garments(group, category),
            const SizedBox(height: 26),
          ],
        ),
      ),
    );
  }

  Widget _occasions(Collection group) {
    final ids = phone.categories.toList();
    int order(String id) =>
        Occasion.fromKey(id)?.index ?? Occasion.values.length;
    ids.sort((a, b) => order(a).compareTo(order(b)));
    if (ids.isEmpty)
      return Text('No styles in stock right now.', style: _type(16));
    return _choices(
      ids,
      expandOdd: false,
      build: (id, width) {
        final occasion = Occasion.fromKey(id);
        final label = occasion?.label ?? id.replaceAll('_', ' ');
        return Material(
          color: _ink,
          borderRadius: BorderRadius.circular(13),
          clipBehavior: Clip.antiAlias,
          child: InkWell(
            key: ValueKey('occasion-$id'),
            onTap: () => phone.chooseCategory(id),
            child: Ink(
              decoration: BoxDecoration(
                image: occasion == null
                    ? null
                    : DecorationImage(
                        image: AssetImage('${occasion.art(group)}.png'),
                        fit: BoxFit.cover,
                        alignment: Alignment.topCenter,
                        filterQuality: FilterQuality.medium,
                      ),
              ),
              child: Ink(
                decoration: const BoxDecoration(
                  gradient: LinearGradient(
                    begin: Alignment.topCenter,
                    end: Alignment.bottomCenter,
                    colors: [
                      Color(0x000e0d0e),
                      Color(0x630e0d0e),
                      Color(0xd9100e0d),
                    ],
                    stops: [.47, .68, 1],
                  ),
                ),
                child: Container(
                  constraints: BoxConstraints(
                    minHeight: math.min(300, width * 1.2),
                  ),
                  alignment: Alignment.bottomCenter,
                  padding: const EdgeInsets.fromLTRB(14, 30, 10, 15),
                  child: Row(
                    children: [
                      Expanded(
                        child: Text(
                          label,
                          style: _type(
                            16,
                            height: 1.1,
                            weight: 550,
                            color: Colors.white,
                          ),
                        ),
                      ),
                      _arrow(color: Colors.white),
                    ],
                  ),
                ),
              ),
            ),
          ),
        );
      },
    );
  }

  Widget _garments(Collection group, String category) {
    final occasion = Occasion.fromKey(category);
    final ids = phone.garments.toList();
    int icon(String id) => occasion?.indexFor(group, id) ?? -1;
    int order(String id) => id == 'full_set'
        ? 1000
        : icon(id) < 0
        ? 100
        : icon(id);
    ids.sort((a, b) => order(a).compareTo(order(b)));
    return Column(
      children: [
        if (occasion != null)
          _Portrait(
            path: '${occasion.art(group)}.png',
            compact: ids.length > 6,
          ),
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 16, 16, 0),
          child: Text(
            occasion?.label ?? category.replaceAll('_', ' '),
            style: _type(30, weight: 650, spacing: -.65),
            textAlign: TextAlign.center,
          ),
        ),
        const SizedBox(height: 6),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16),
          child: Text.rich(
            TextSpan(
              children: [
                TextSpan(text: group.title, style: _type(16, weight: 600)),
                TextSpan(
                  text: '  ·  Pick a garment to try on',
                  style: _type(16, weight: 400, color: _muted),
                ),
              ],
            ),
            textAlign: TextAlign.center,
          ),
        ),
        const SizedBox(height: 26),
        _choices(
          ids,
          expandOdd: true,
          build: (id, width) {
            final i = icon(id);
            final label = i >= 0
                ? occasion!.titles(group)[i]
                : id == 'full_set'
                ? 'Full set'
                : id.replaceAll('_', ' ');
            return Material(
              color: const Color(0xfaffffff),
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(16),
                side: const BorderSide(color: Color(0x142b4656)),
              ),
              clipBehavior: Clip.antiAlias,
              child: InkWell(
                key: ValueKey('garment-$id'),
                onTap: () => phone.select(id),
                child: Container(
                  padding: const EdgeInsets.fromLTRB(10, 10, 8, 10),
                  constraints: const BoxConstraints(minHeight: 66),
                  child: Row(
                    children: [
                      if (i >= 0)
                        ClipOval(
                          child: Image.asset(
                            '${occasion!.art(group)}-$i.png',
                            width: 37,
                            height: 37,
                            excludeFromSemantics: true,
                            filterQuality: FilterQuality.medium,
                          ),
                        ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          width < 210
                              ? label.replaceAll(' T-shirt', '\nT-shirt')
                              : label,
                          semanticsLabel: label,
                          style: _type(14.5, weight: 550, height: 1.13),
                        ),
                      ),
                      const SizedBox(width: 2),
                      _arrow(),
                    ],
                  ),
                ),
              ),
            );
          },
        ),
      ],
    );
  }

  Widget _choices(
    List<String> ids, {
    required bool expandOdd,
    required Widget Function(String, double) build,
  }) => Padding(
    padding: const EdgeInsets.symmetric(horizontal: 18),
    child: LayoutBuilder(
      builder: (context, box) {
        final single =
            box.maxWidth < 318 ||
            MediaQuery.textScalerOf(context).scale(15) > 16.5;
        return Wrap(
          spacing: 12,
          runSpacing: 12,
          alignment: WrapAlignment.center,
          children: [
            for (final id in ids)
              Builder(
                builder: (_) {
                  final wide =
                      single ||
                      (expandOdd && ids.length.isOdd && id == ids.last);
                  final width = wide ? box.maxWidth : (box.maxWidth - 12) / 2;
                  return SizedBox(width: width, child: build(id, width));
                },
              ),
          ],
        );
      },
    ),
  );
}

class _Portrait extends StatelessWidget {
  const _Portrait({required this.path, required this.compact});
  final String path;
  final bool compact;
  @override
  Widget build(BuildContext context) {
    final height = compact ? 304.0 : 356.0;
    final shape = BorderRadius.circular(160);
    return SizedBox(
      height: height + 18,
      width: double.infinity,
      child: Stack(
        alignment: Alignment.center,
        children: [
          for (final right in [false, true])
            Positioned(
              left: right ? null : -164,
              right: right ? -164 : null,
              top: right ? 14 : height - 286,
              child: Container(
                width: 300,
                height: 300,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  border: Border.all(
                    color: const Color(0xafffffff),
                    width: 1.3,
                  ),
                ),
              ),
            ),
          Container(
            height: height + 16,
            width: height * .68 + 16,
            padding: const EdgeInsets.all(5),
            decoration: BoxDecoration(
              borderRadius: shape,
              border: Border.all(color: const Color(0x99ffffff), width: 1.4),
            ),
            child: Container(
              padding: const EdgeInsets.all(5),
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: shape,
                boxShadow: const [
                  BoxShadow(
                    color: Color(0x23213648),
                    offset: Offset(0, 9),
                    blurRadius: 23,
                  ),
                ],
              ),
              child: ClipRRect(
                borderRadius: shape,
                child: Image.asset(
                  path,
                  fit: BoxFit.cover,
                  alignment: Alignment.topCenter,
                  excludeFromSemantics: true,
                  filterQuality: FilterQuality.medium,
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
