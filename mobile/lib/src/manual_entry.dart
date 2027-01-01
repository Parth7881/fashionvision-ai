part of '../store_screens.dart';

/// Inline so a navigation overlay cannot outlive the selected fitting.
class _ManualEntry extends StatefulWidget {
  const _ManualEntry({
    required this.initial,
    required this.chest,
    required this.waist,
    required this.labels,
    required this.close,
  });
  final Inputs initial;
  final bool chest, waist;
  final List<(String, String)> labels;
  final ValueChanged<Inputs> close;

  @override
  State<_ManualEntry> createState() => _ManualEntryState();
}

class _TapeField {
  _TapeField(Measurement? initial)
    : text = TextEditingController(text: initial?.amount.toString()),
      unit = initial?.unit;
  final TextEditingController text;
  Unit? unit;
  Unit? previousUnit;

  void choose(Unit next) {
    if (unit == next) return;
    if (text.text.trim().isNotEmpty) previousUnit ??= unit;
    if (previousUnit == next) previousUnit = null;
    unit = next;
  }

  String? validate(String? raw) {
    final value = raw?.trim() ?? '';
    if (value.isEmpty) return null;
    if (!RegExp(r'^[0-9]{1,6}(?:\.[0-9]{1,3})?$').hasMatch(value) ||
        num.parse(value) <= 0) {
      return 'Enter a positive number with up to 3 decimal places.';
    }
    if (unit == null) return 'Choose cm or in.';
    if (previousUnit != null) {
      return 'Re-enter the reading in ${unit == Unit.cm ? 'cm' : 'inches'}, or clear it to skip.';
    }
    return null;
  }

  Measurement? read() => text.text.trim().isEmpty
      ? null
      : Measurement(num.parse(text.text.trim()), unit!);
}

class _ManualEntryState extends State<_ManualEntry> {
  final form = GlobalKey<FormState>();
  late final chest = _TapeField(widget.initial.chest);
  late final waist = _TapeField(switch (widget.initial.waist) {
    Measurement m => m,
    _ => null,
  });
  late (String, String)? label = switch (widget.initial.waist) {
    WaistLabel w => (w.label, w.system),
    _ => null,
  };
  late bool useLabel = label != null;
  bool labelMissing = false;

  @override
  void dispose() {
    chest.text.dispose();
    waist.text.dispose();
    super.dispose();
  }

  void _save() {
    final valid = form.currentState!.validate();
    setState(() => labelMissing = useLabel && label == null);
    if (!valid || labelMissing) return;
    widget.close(
      Inputs(
        chest: widget.chest ? chest.read() : null,
        waist: !widget.waist
            ? null
            : useLabel
            ? WaistLabel(label!.$1, label!.$2)
            : waist.read(),
      ),
    );
  }

  Widget _option(String name, bool selected, VoidCallback select) => Semantics(
    selected: selected,
    child: OutlinedButton(
      onPressed: select,
      style: OutlinedButton.styleFrom(
        minimumSize: const Size(64, 48),
        backgroundColor: selected ? _ink : Colors.white,
        side: BorderSide(color: selected ? _ink : const Color(0xff8794a0)),
        padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 10),
      ),
      child: Text(
        name,
        style: _type(16, color: selected ? Colors.white : _ink, weight: 540),
      ),
    ),
  );

  Widget _tape(String name, _TapeField field) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      TextFormField(
        key: ValueKey('manual-' + name.toLowerCase()),
        controller: field.text,
        onChanged: (_) => field.previousUnit = null,
        autocorrect: false,
        enableSuggestions: false,
        enableIMEPersonalizedLearning: false,
        keyboardType: const TextInputType.numberWithOptions(decimal: true),
        validator: field.validate,
        style: _type(20),
        decoration: InputDecoration(
          labelText: '$name circumference',
          labelStyle: _type(16, color: _muted),
          helperText: field == chest
              ? 'Keep the tape level around your chest, just under your arms.'
              : 'Measure around your natural waist. Keep the tape level.',
          helperMaxLines: 5,
          errorMaxLines: 3,
          filled: true,
          fillColor: Colors.white,
          border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
        ),
      ),
      const SizedBox(height: 10),
      Semantics(
        container: true,
        label: '$name unit',
        child: Wrap(
          spacing: 8,
          runSpacing: 6,
          children: [
            for (final u in Unit.values)
              _option(u == Unit.cm ? 'cm' : 'in', field.unit == u, () {
                setState(() => field.choose(u));
                form.currentState!.validate();
              }),
          ],
        ),
      ),
    ],
  );

  void _mode(bool toLabel) {
    if (toLabel == useLabel) return;
    setState(() {
      useLabel = toLabel;
      label = null;
      labelMissing = false;
      waist.text.clear();
      waist.unit = null;
      waist.previousUnit = null;
    });
  }

  @override
  Widget build(BuildContext context) => _paper(
    SingleChildScrollView(
      padding: const EdgeInsets.fromLTRB(22, 18, 22, 28),
      child: Form(
        key: form,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                IconButton(
                  tooltip: 'Cancel changes',
                  onPressed: () => widget.close(widget.initial),
                  icon: _arrow(back: true, color: _ink),
                ),
                Expanded(child: Center(child: _brand())),
                const SizedBox(width: 48),
              ],
            ),
            const SizedBox(height: 26),
            Text(
              'Your measurements',
              style: _type(31, weight: 620, spacing: -0.7),
            ),
            const SizedBox(height: 8),
            Text(
              'Use a body tape. Leave any field blank to skip it. We’ll check the store’s size chart for this fitting.',
              style: _type(16, color: _muted, height: 1.36),
            ),
            if (widget.chest) ...[
              const SizedBox(height: 28),
              _tape('Chest', chest),
            ],
            if (widget.waist) ...[
              const SizedBox(height: 26),
              Text('Waist', style: _type(22, weight: 600)),
              const SizedBox(height: 10),
              if (widget.labels.isNotEmpty)
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    _option('Body tape', !useLabel, () => _mode(false)),
                    _option('Trouser label', useLabel, () => _mode(true)),
                  ],
                ),
              const SizedBox(height: 18),
              if (!useLabel)
                _tape('Waist', waist)
              else ...[
                Text(
                  'Choose your label and size system. If yours is missing, use a tape or skip. A label match doesn’t confirm fit.',
                  style: _type(16, color: _muted, height: 1.35),
                ),
                const SizedBox(height: 12),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    for (final pair in widget.labels)
                      _option(
                        '${pair.$1} · ${pair.$2}',
                        label == pair,
                        () => setState(() {
                          label = pair;
                          labelMissing = false;
                        }),
                      ),
                  ],
                ),
                if (labelMissing)
                  Semantics(
                    liveRegion: true,
                    child: Text(
                      'Select a label or switch to Body tape.',
                      style: _type(15, color: const Color(0xff982f20)),
                    ),
                  ),
              ],
            ],
            const SizedBox(height: 30),
            _action('Use measurements', _save),
            const SizedBox(height: 6),
            TextButton(
              onPressed: () => widget.close(const Inputs()),
              style: TextButton.styleFrom(minimumSize: const Size(48, 48)),
              child: Text('Skip measurements', style: _type(16, color: _muted)),
            ),
          ],
        ),
      ),
    ),
  );
}
