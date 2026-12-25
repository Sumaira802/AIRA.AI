import 'package:flutter/material.dart';

import '../core/theme.dart';
import '../models/models.dart';
import 'glass_card.dart';

class CpuCard extends StatelessWidget {
  final Metrics? m;
  const CpuCard({super.key, required this.m});

  @override
  Widget build(BuildContext context) {
    final cpu = m?.cpu ?? 0;
    return GlassCard(
      title: 'CPU',
      icon: Icons.memory,
      child: Row(
        children: [
          SizedBox(
            width: 62,
            height: 62,
            child: Stack(
              alignment: Alignment.center,
              children: [
                SizedBox(
                  width: 62,
                  height: 62,
                  child: CircularProgressIndicator(
                    value: cpu / 100,
                    strokeWidth: 6,
                    backgroundColor: Colors.white.withAlpha(20),
                    color: AppColors.cyan,
                  ),
                ),
                Text('${cpu.round()}%',
                    style: const TextStyle(
                        fontWeight: FontWeight.bold, color: AppColors.cyan)),
              ],
            ),
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Text('${m?.cores ?? 0} cores',
                style: const TextStyle(fontSize: 12, color: AppColors.textDim)),
          ),
        ],
      ),
    );
  }
}

class RamCard extends StatelessWidget {
  final Metrics? m;
  const RamCard({super.key, required this.m});

  @override
  Widget build(BuildContext context) {
    return GlassCard(
      title: 'RAM',
      icon: Icons.speed,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text.rich(TextSpan(children: [
            TextSpan(
                text: '${(m?.ramUsed ?? 0).toStringAsFixed(0)} GB',
                style:
                    const TextStyle(fontSize: 20, fontWeight: FontWeight.bold)),
            TextSpan(
                text: ' / ${(m?.ramTotal ?? 0).toStringAsFixed(0)} GB',
                style: const TextStyle(fontSize: 12, color: AppColors.textDim)),
          ])),
          const SizedBox(height: 14),
          ClipRRect(
            borderRadius: BorderRadius.circular(6),
            child: LinearProgressIndicator(
              value: (m?.ramPercent ?? 0) / 100,
              minHeight: 6,
              backgroundColor: Colors.white.withAlpha(20),
              color: AppColors.violet,
            ),
          ),
        ],
      ),
    );
  }
}

class BatteryCard extends StatelessWidget {
  final Metrics? m;
  const BatteryCard({super.key, required this.m});

  @override
  Widget build(BuildContext context) {
    final pct = m?.batteryPercent;
    if (m != null && pct == null) {
      return const GlassCard(
        title: 'Battery',
        icon: Icons.battery_unknown,
        child: Text('No battery detected on this device',
            style: TextStyle(color: AppColors.textDim, fontSize: 12.5)),
      );
    }
    final charging = m?.batteryPlugged ?? false;
    final value = (pct ?? 0).toDouble();
    final color = charging
        ? AppColors.green
        : (value <= 20 ? AppColors.red : (value <= 40 ? AppColors.amber : AppColors.cyan));
    final mins = m?.batteryMinutes;
    String status;
    if (pct == null) {
      status = 'Reading...';
    } else if (charging) {
      status = 'Charging';
    } else if (mins != null) {
      status = 'On battery, ${mins ~/ 60}h ${mins % 60}m left';
    } else {
      status = 'On battery';
    }
    return GlassCard(
      title: 'Battery',
      icon: charging ? Icons.battery_charging_full : Icons.battery_std,
      trailing: charging
          ? const Icon(Icons.bolt, size: 18, color: AppColors.green)
          : null,
      child: Row(
        children: [
          Text(pct == null ? '--' : '$pct%',
              style: TextStyle(
                  fontSize: 26, fontWeight: FontWeight.bold, color: color)),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                ClipRRect(
                  borderRadius: BorderRadius.circular(6),
                  child: LinearProgressIndicator(
                    value: value / 100,
                    minHeight: 8,
                    backgroundColor: Colors.white.withAlpha(20),
                    color: color,
                  ),
                ),
                const SizedBox(height: 8),
                Text(status,
                    style: const TextStyle(
                        fontSize: 12, color: AppColors.textDim)),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class DiskCard extends StatelessWidget {
  final Metrics? m;
  const DiskCard({super.key, required this.m});

  @override
  Widget build(BuildContext context) {
    return GlassCard(
      title: 'Disk',
      icon: Icons.storage,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            '${(m?.diskUsed ?? 0).toStringAsFixed(0)} GB of ${(m?.diskTotal ?? 0).toStringAsFixed(0)} GB used',
            style: const TextStyle(fontSize: 13),
          ),
          const SizedBox(height: 10),
          ClipRRect(
            borderRadius: BorderRadius.circular(6),
            child: LinearProgressIndicator(
              value: (m?.diskPercent ?? 0) / 100,
              minHeight: 8,
              backgroundColor: Colors.white.withAlpha(20),
              color: AppColors.amber,
            ),
          ),
        ],
      ),
    );
  }
}
