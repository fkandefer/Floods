#!/usr/bin/env python3
"""
Cache management utilities for the flood monitoring system.
"""

import os
import time
from datetime import datetime, timedelta
from typing import Dict, List, Any
import pickle
from flood_monitoring.core.cache_config import CACHE_SETTINGS


class CacheManager:
    """Utility class for managing cache files and performance."""

    def __init__(self, cache_dir: str):
        self.cache_dir = cache_dir
        self.ensure_cache_dir()

    def ensure_cache_dir(self):
        """Ensure cache directory exists."""
        if not os.path.exists(self.cache_dir):
            os.makedirs(self.cache_dir)

    def cleanup_expired_cache(self):
        """Remove expired cache files."""
        removed_count = 0
        total_size_freed = 0

        try:
            for filename in os.listdir(self.cache_dir):
                if not filename.endswith('.pkl'):
                    continue

                filepath = os.path.join(self.cache_dir, filename)

                try:
                    with open(filepath, 'rb') as f:
                        cache_data = pickle.load(f)

                    age = datetime.now() - cache_data['timestamp']
                    if age.total_seconds() > (cache_data['ttl_hours'] * 3600):
                        file_size = os.path.getsize(filepath)
                        os.remove(filepath)
                        removed_count += 1
                        total_size_freed += file_size

                except Exception as e:
                    print(f"Error processing cache file {filename}: {e}")
                    try:
                        os.remove(filepath)
                        removed_count += 1
                    except:
                        pass

        except Exception as e:
            print(f"Error during cache cleanup: {e}")

        return {
            'removed_files': removed_count,
            'size_freed_mb': total_size_freed / (1024 * 1024)
        }

    def get_cache_statistics(self) -> Dict[str, Any]:
        """Get detailed cache statistics."""
        stats = {
            'total_files': 0,
            'total_size_mb': 0.0,
            'expired_files': 0,
            'valid_files': 0,
            'oldest_file': None,
            'newest_file': None,
            'files_by_type': {}
        }

        try:
            file_times = []

            for filename in os.listdir(self.cache_dir):
                if not filename.endswith('.pkl'):
                    continue

                filepath = os.path.join(self.cache_dir, filename)
                file_size = os.path.getsize(filepath)
                file_mtime = datetime.fromtimestamp(os.path.getmtime(filepath))

                stats['total_files'] += 1
                stats['total_size_mb'] += file_size / (1024 * 1024)
                file_times.append(file_mtime)

                cache_type = 'unknown'
                if 'stations_' in filename:
                    cache_type = 'stations'
                elif 'measurements_' in filename:
                    cache_type = 'measurements'

                if cache_type not in stats['files_by_type']:
                    stats['files_by_type'][cache_type] = {
                        'count': 0, 'size_mb': 0.0}

                stats['files_by_type'][cache_type]['count'] += 1
                stats['files_by_type'][cache_type]['size_mb'] += file_size / \
                    (1024 * 1024)

                try:
                    with open(filepath, 'rb') as f:
                        cache_data = pickle.load(f)

                    age = datetime.now() - cache_data['timestamp']
                    if age.total_seconds() > (cache_data['ttl_hours'] * 3600):
                        stats['expired_files'] += 1
                    else:
                        stats['valid_files'] += 1

                except:
                    stats['expired_files'] += 1

            if file_times:
                stats['oldest_file'] = min(file_times)
                stats['newest_file'] = max(file_times)

        except Exception as e:
            print(f"Error getting cache statistics: {e}")

        return stats

    def force_cleanup_by_size(self, max_size_mb: float):
        """Remove oldest cache files if total size exceeds limit."""
        current_stats = self.get_cache_statistics()

        if current_stats['total_size_mb'] <= max_size_mb:
            return {'removed_files': 0, 'size_freed_mb': 0.0}

        files_with_age = []

        try:
            for filename in os.listdir(self.cache_dir):
                if not filename.endswith('.pkl'):
                    continue

                filepath = os.path.join(self.cache_dir, filename)
                file_mtime = datetime.fromtimestamp(os.path.getmtime(filepath))
                file_size = os.path.getsize(filepath)

                files_with_age.append({
                    'path': filepath,
                    'mtime': file_mtime,
                    'size': file_size
                })

            files_with_age.sort(key=lambda x: x['mtime'])

            removed_count = 0
            total_size_freed = 0
            current_size_mb = current_stats['total_size_mb']

            for file_info in files_with_age:
                if current_size_mb <= max_size_mb:
                    break

                try:
                    os.remove(file_info['path'])
                    removed_count += 1
                    file_size_mb = file_info['size'] / (1024 * 1024)
                    total_size_freed += file_size_mb
                    current_size_mb -= file_size_mb
                except Exception as e:
                    print(f"Error removing file {file_info['path']}: {e}")

            return {
                'removed_files': removed_count,
                'size_freed_mb': total_size_freed
            }

        except Exception as e:
            print(f"Error during size-based cleanup: {e}")
            return {'removed_files': 0, 'size_freed_mb': 0.0}


def main():
    """Command line utility for cache management."""
    import sys
    import argparse

    parser = argparse.ArgumentParser(
        description='Flood Monitoring Cache Manager')
    parser.add_argument('--cleanup', action='store_true',
                        help='Clean up expired cache files')
    parser.add_argument('--stats', action='store_true',
                        help='Show cache statistics')
    parser.add_argument('--cache-dir', default='.cache',
                        help='Cache directory path')

    args = parser.parse_args()

    cache_manager = CacheManager(args.cache_dir)

    if args.stats:
        stats = cache_manager.get_cache_statistics()
        print("\n📊 Cache Statistics:")
        print(f"  Total files: {stats['total_files']}")
        print(f"  Total size: {stats['total_size_mb']:.2f} MB")
        print(f"  Valid files: {stats['valid_files']}")
        print(f"  Expired files: {stats['expired_files']}")

        if stats['oldest_file']:
            print(f"  Oldest file: {stats['oldest_file']}")
        if stats['newest_file']:
            print(f"  Newest file: {stats['newest_file']}")

        print("\n📂 Files by type:")
        for cache_type, type_stats in stats['files_by_type'].items():
            print(
                f"  {cache_type}: {type_stats['count']} files, {type_stats['size_mb']:.2f} MB")

    if args.cleanup:
        print("\n🧹 Cleaning up expired cache files...")
        result = cache_manager.cleanup_expired_cache()
        print(f"  Removed {result['removed_files']} files")
        print(f"  Freed {result['size_freed_mb']:.2f} MB")

        max_size = CACHE_SETTINGS.get('max_cache_size_mb', 50)
        size_result = cache_manager.force_cleanup_by_size(max_size)
        if size_result['removed_files'] > 0:
            print(
                f"  Size limit enforcement: removed {size_result['removed_files']} files")
            print(
                f"  Additional space freed: {size_result['size_freed_mb']:.2f} MB")


if __name__ == "__main__":
    main()
