# Installing the map on a Garmin watch

The build produces a standard Garmin `.img` map file. How to put a custom `.img` map on a
watch depends on the model and its firmware, and Garmin does not document it for the fenix. This
project does not describe the procedure itself; follow the guides below.

> **No warranty.** This project is provided as is. It is not affiliated with or endorsed by
> Garmin, and has not been verified on a device. You copy files to your watch at your own risk.
> Check the guides for your model, and back up the watch's `Garmin` folder first.

## Guides

- [OSM Map On Garmin / Download](https://wiki.openstreetmap.org/wiki/OSM_Map_On_Garmin/Download):
  where `.img` files go and how Garmin devices load them.
- [Garmin forum: custom maps on the fenix 7](https://forums.garmin.com/outdoor-recreation/outdoor-recreation/f/fenix-7-series/282826/garmin-custom-maps-working)

## Copying files from a Mac

Recent Garmin watches connect over USB as an MTP device, which the Mac's Finder cannot browse. A
third-party MTP tool is needed; [OpenMTP](https://github.com/ganeshrvel/OpenMTP) is a free one
([website and instructions](https://openmtp.ganeshrvel.com)). Quit Garmin Express and other apps
that use the watch before connecting.

## The files

Ready-made maps are on the [releases page](https://github.com/amari97/swisstopo-garmin/releases),
with SHA-256 sums to check the download. If you pass a map on, the credit in
[`DATA_LICENSE.md`](../DATA_LICENSE.md) must go with it.
