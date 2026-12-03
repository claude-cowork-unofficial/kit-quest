using System;
using System.Collections.Generic;

namespace KitQuest
{
    /// <summary>Image lookup. The Windows build loads embedded PNGs; tests use blank images.</summary>
    public static class Assets
    {
        public static Func<string, Sprite> Loader = name => null;
        static readonly Dictionary<string, Sprite> cache = new Dictionary<string, Sprite>();
        static readonly Sprite blank = new Sprite(1, 1);

        public static void ClearCache() { cache.Clear(); }

        public static Sprite Get(string name)
        {
            Sprite s;
            if (cache.TryGetValue(name, out s)) return s;
            s = Loader(name) ?? blank;
            cache[name] = s;
            return s;
        }

        public static Sprite Kit(string form, string frame, bool fire) { return Get("kit_" + form + "_" + frame + "_" + (fire ? 1 : 0)); }
        public static Sprite Tile(int theme, bool castle, string name) { return Get("tile_" + theme + "_" + (castle ? 1 : 0) + "_" + name); }
        public static Sprite Gem(int f) { return Get("gem_" + (((f % 4) + 4) % 4)); }
        public static Sprite Item(string kind) { return Get("item_" + kind); }
    }
}
