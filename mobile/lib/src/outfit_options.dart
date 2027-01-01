part of '../store_screens.dart';

/// Scoped to the input screen. No dialog route can survive session cleanup.
class _OutfitOptions extends StatefulWidget {
  const _OutfitOptions({
    required this.options,
    required this.initial,
    required this.changed,
  });
  final List<Garment> options;
  final OutfitPreferences? initial;
  final ValueChanged<OutfitPreferences> changed;

  @override
  State<_OutfitOptions> createState() => _OutfitOptionsState();
}

class _OutfitOptionsState extends State<_OutfitOptions> {
  bool open = false;
  late final items = {...?widget.initial?.preferred};
  late final colours = {...?widget.initial?.colours};

  void update(VoidCallback edit) {
    setState(edit);
    widget.changed(OutfitPreferences(items: items, selected: colours));
  }

  Widget option<T>(Set<T> values, T value, String label, String key) {
    final selected = values.contains(value);
    return Semantics(
      selected: selected,
      child: OutlinedButton(
        key: ValueKey(key),
        style: OutlinedButton.styleFrom(
          backgroundColor: selected ? _ink : Colors.white,
          foregroundColor: selected ? Colors.white : _ink,
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
          minimumSize: const Size(48, 48),
        ),
        onPressed: !selected && values.length >= 4
            ? null
            : () => update(() {
                if (selected) {
                  values.remove(value);
                } else {
                  values.add(value);
                }
              }),
        child: Text(
          '${selected ? "✓  " : ""}$label',
          style: _type(15, color: selected ? Colors.white : _ink),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    if (widget.options.isEmpty) return const SizedBox.shrink();
    final palette =
        widget.options
            .map((g) => g.colour)
            .where((name) => name.trim() == name && name.runes.length <= 128)
            .toSet()
            .toList()
          ..sort();
    final count = items.length + colours.length;
    return Container(
      margin: const EdgeInsets.only(top: 14, bottom: 6),
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 4),
      decoration: BoxDecoration(
        color: const Color(0xfffaf7f2),
        borderRadius: BorderRadius.circular(16),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          TextButton(
            key: const ValueKey('outfit-options'),
            onPressed: () => setState(() => open = !open),
            child: Row(
              children: [
                Expanded(
                  child: Text(
                    count == 0
                        ? 'Outfit preferences'
                        : 'Outfit preferences ($count)',
                    style: _type(16, weight: 620),
                  ),
                ),
                Text(
                  open
                      ? 'Done'
                      : count == 0
                      ? 'Optional  +'
                      : 'Edit',
                  style: _type(14, color: _muted),
                ),
              ],
            ),
          ),
          if (open) ...[
            Text(
              'Choose up to 4 colours and 4 items for this fitting. We’ll prioritise matches that meet stock and size checks.',
              style: _type(14, color: _muted, height: 1.35),
            ),
            const SizedBox(height: 14),
            Text('Preferred colours', style: _type(16, weight: 600)),
            const SizedBox(height: 6),
            Wrap(
              spacing: 6,
              runSpacing: 6,
              children: [
                for (final name in palette)
                  option(colours, name, name, 'outfit-colour-$name'),
              ],
            ),
            const SizedBox(height: 14),
            Text('Preferred items', style: _type(16, weight: 600)),
            const SizedBox(height: 6),
            ConstrainedBox(
              constraints: const BoxConstraints(maxHeight: 180),
              child: ListView.separated(
                primary: false,
                shrinkWrap: true,
                itemCount: widget.options.length,
                separatorBuilder: (_, _) => const SizedBox(height: 6),
                itemBuilder: (context, i) {
                  final g = widget.options[i];
                  return option(
                    items,
                    g,
                    [
                      g.brand,
                      g.type.replaceAll('_', ' '),
                      g.colour,
                      g.label,
                      if (g.code != null) g.code!,
                    ].join(' · '),
                    'outfit-item-$i',
                  );
                },
              ),
            ),
            Align(
              alignment: Alignment.centerLeft,
              child: TextButton(
                key: const ValueKey('outfit-clear'),
                onPressed: count == 0
                    ? null
                    : () => update(() {
                        items.clear();
                        colours.clear();
                      }),
                child: Text(
                  'Clear preferences',
                  style: _type(
                    15,
                    weight: 600,
                    color: count == 0 ? _muted : _ink,
                  ),
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }
}
