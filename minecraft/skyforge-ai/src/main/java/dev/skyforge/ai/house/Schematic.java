package dev.skyforge.ai.house;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.NbtUtils;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.BedPart;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;
import net.minecraft.world.level.block.state.properties.DoubleBlockHalf;
import net.minecraft.world.level.block.state.properties.SlabType;

/** A building from a file, in one plain form whatever program saved it. Cells run x first, then z, then y. */
public final class Schematic {
   public static final int WIDE = 160, TALL = 256, MOST = 200000;
   private static final List<String> WOODS = List.of("dark_oak_", "pale_oak_", "oak_", "spruce_", "birch_", "jungle_", "acacia_", "mangrove_", "cherry_", "bamboo_", "crimson_", "warped_", "stripped_");

   public String name = "build";
   public int w, h, d, unknown;
   public boolean old;                              // from before blocks remembered how they join up
   public List<BlockState> palette = new ArrayList<>();
   public int[] cells = new int[0];
   public final Map<Integer, CompoundTag> extra = new HashMap<>();

   public int index(int x, int y, int z) {
      return x + z * w + y * w * d;
   }

   public BlockState at(int x, int y, int z) {
      return x < 0 || y < 0 || z < 0 || x >= w || y >= h || z >= d ? Blocks.AIR.defaultBlockState() : palette.get(cells[index(x, y, z)]);
   }

   public static boolean empty(BlockState s) {
      return s.isAir() || s.is(Blocks.STRUCTURE_VOID) || s.is(Blocks.MOVING_PISTON);
   }

   public int blocks() {
      boolean[] air = new boolean[palette.size()];
      for (int i = 0; i < air.length; i++) {
         air[i] = empty(palette.get(i));
      }
      int n = 0;
      for (int c : cells) {
         n += air[c] ? 0 : 1;
      }
      return n;
   }

   /** What is wrong with it, or null. */
   public String wrong() {
      if (w < 1 || h < 1 || d < 1 || w > WIDE || d > WIDE || h > TALL) {
         return name + " is " + w + " by " + d + " and " + h + " high. The most I can build is " + WIDE + " by " + WIDE + ", " + TALL + " high.";
      }
      if (cells.length != w * h * d) {
         return name + " is damaged: its blocks don't fill its size.";
      }
      for (int c : cells) {
         if (c < 0 || c >= palette.size()) {
            return name + " is damaged: it uses blocks it doesn't list.";
         }
      }
      int n = blocks();
      return n == 0 ? "There is nothing in " + name + "." : n > MOST ? name + " has " + n + " blocks. The most I can build is " + MOST + "." : null;
   }

   /** Cuts away empty rows round the outside, so it stands on the ground and turns about its own middle. */
   public void trim() {
      int x0 = w, y0 = h, z0 = d, x1 = -1, y1 = -1, z1 = -1;
      for (int y = 0; y < h; y++) {
         for (int z = 0; z < d; z++) {
            for (int x = 0; x < w; x++) {
               if (!empty(at(x, y, z))) {
                  x0 = Math.min(x0, x);
                  y0 = Math.min(y0, y);
                  z0 = Math.min(z0, z);
                  x1 = Math.max(x1, x);
                  y1 = Math.max(y1, y);
                  z1 = Math.max(z1, z);
               }
            }
         }
      }
      if (x1 < 0 || x0 == 0 && y0 == 0 && z0 == 0 && x1 == w - 1 && y1 == h - 1 && z1 == d - 1) {
         return;
      }
      int nw = x1 - x0 + 1, nh = y1 - y0 + 1, nd = z1 - z0 + 1;
      int[] kept = new int[nw * nh * nd];
      Map<Integer, CompoundTag> more = new HashMap<>();
      for (int y = 0, i = 0; y < nh; y++) {
         for (int z = 0; z < nd; z++) {
            for (int x = 0; x < nw; x++, i++) {
               int was = index(x + x0, y + y0, z + z0);
               kept[i] = cells[was];
               if (extra.containsKey(was)) {
                  more.put(i, extra.get(was));
               }
            }
         }
      }
      w = nw;
      h = nh;
      d = nd;
      cells = kept;
      extra.clear();
      extra.putAll(more);
   }

   // ---- sending and keeping ----

   public CompoundTag write() {
      CompoundTag t = new CompoundTag();
      t.putString("name", name);
      t.putBoolean("old", old);
      t.putIntArray("size", new int[]{w, h, d});
      ListTag p = new ListTag(), e = new ListTag();
      palette.forEach(s -> p.add(NbtUtils.writeBlockState(s)));
      extra.forEach((i, tag) -> {
         CompoundTag c = new CompoundTag();
         c.putInt("i", i);
         c.put("nbt", tag);
         e.add(c);
      });
      t.put("palette", p);
      t.putIntArray("cells", cells);
      t.put("extra", e);
      return t;
   }

   public static Schematic read(CompoundTag t) {
      Schematic s = new Schematic();
      String n = t.getString("name").replaceAll("[^\\p{L}\\p{N} _.-]", "").strip();
      s.name = n.isEmpty() ? "build" : n.substring(0, Math.min(40, n.length()));
      s.old = t.getBoolean("old");
      int[] size = t.getIntArray("size");
      if (size.length == 3) {
         s.w = size[0];
         s.h = size[1];
         s.d = size[2];
      }
      for (var tag : t.getList("palette", 10)) {
         s.palette.add(NbtUtils.readBlockState(BuiltInRegistries.BLOCK.asLookup(), (CompoundTag)tag));
      }
      s.cells = t.getIntArray("cells");
      for (var tag : t.getList("extra", 10)) {
         s.extra.put(((CompoundTag)tag).getInt("i"), ((CompoundTag)tag).getCompound("nbt"));
      }
      return s;
   }

   // ---- what it takes ----

   /** The other half of a door, a bed or a tall flower comes with the first. */
   public static boolean comesWith(BlockState s) {
      return s.hasProperty(BlockStateProperties.DOUBLE_BLOCK_HALF) && s.getValue(BlockStateProperties.DOUBLE_BLOCK_HALF) == DoubleBlockHalf.UPPER
         || s.hasProperty(BlockStateProperties.BED_PART) && s.getValue(BlockStateProperties.BED_PART) == BedPart.HEAD || s.is(Blocks.PISTON_HEAD);
   }

   /** The item one of these is placed with; AIR when there is none. */
   public static Item item(BlockState s) {
      Block b = s.getBlock();
      if (b == Blocks.WATER || b == Blocks.LAVA) {
         return !s.getFluidState().isSource() ? Items.AIR : b == Blocks.WATER ? Items.WATER_BUCKET : Items.LAVA_BUCKET;
      }
      if (b == Blocks.DIRT_PATH || b == Blocks.FARMLAND) {
         return Items.DIRT;
      }
      Item i = b.asItem();
      return i == Items.AIR && BuiltInRegistries.BLOCK.getKey(b).getPath().startsWith("potted_") ? Items.FLOWER_POT : i;
   }

   public static int amount(BlockState s) {
      return s.hasProperty(BlockStateProperties.SLAB_TYPE) && s.getValue(BlockStateProperties.SLAB_TYPE) == SlabType.DOUBLE ? 2
         : s.hasProperty(BlockStateProperties.CANDLES) ? s.getValue(BlockStateProperties.CANDLES)
         : s.hasProperty(BlockStateProperties.PICKLES) ? s.getValue(BlockStateProperties.PICKLES)
         : s.hasProperty(BlockStateProperties.EGGS) ? s.getValue(BlockStateProperties.EGGS)
         : s.is(Blocks.SNOW) ? s.getValue(BlockStateProperties.LAYERS) : 1;
   }

   /** What it costs in planks if the suit shapes it from wood; -1 when it isn't made of wood. */
   public static int planks(BlockState s) {
      var key = BuiltInRegistries.BLOCK.getKey(s.getBlock());
      String p = key.getPath();
      if (!key.getNamespace().equals("minecraft")) {
         return -1;
      }
      int one = switch (p) {
         case "ladder", "torch", "wall_torch" -> 1;
         case "crafting_table" -> 4;
         case "chest" -> 8;
         case "barrel" -> 7;
         default -> WOODS.stream().noneMatch(p::startsWith) ? -1
            : p.endsWith("_planks") || p.endsWith("_slab") || p.endsWith("_button") || p.endsWith("_mosaic") ? 1
            : p.endsWith("_stairs") || p.endsWith("_door") || p.endsWith("_fence") || p.endsWith("_pressure_plate") || p.endsWith("_sign") && !p.endsWith("hanging_sign") ? 2
            : p.endsWith("_trapdoor") ? 3
            : p.endsWith("_fence_gate") || p.endsWith("_log") || p.endsWith("_wood") || p.endsWith("_stem") || p.endsWith("_hyphae") ? 4 : -1;
      };
      return one < 0 ? -1 : one * amount(s);
   }

   /** The shopping list, most first. */
   public Map<Item, Integer> needs() {
      int[] count = new int[palette.size()];
      for (int c : cells) {
         count[c]++;
      }
      Map<Item, Integer> all = new HashMap<>();
      for (int i = 0; i < count.length; i++) {
         BlockState s = palette.get(i);
         if (count[i] > 0 && !empty(s) && !comesWith(s) && item(s) != Items.AIR) {
            all.merge(item(s), item(s) == Items.WATER_BUCKET ? 1 : count[i] * amount(s), (a, b) -> item(s) == Items.WATER_BUCKET ? 1 : a + b);
         }
      }
      Map<Item, Integer> out = new LinkedHashMap<>();
      all.entrySet().stream().sorted((a, b) -> b.getValue() - a.getValue()).forEach(e -> out.put(e.getKey(), e.getValue()));
      return out;
   }

   /** From the ground up; what hangs on other blocks goes in when they stand. */
   public List<House.Step> steps() {
      List<House.Step> solid = new ArrayList<>(), rest = new ArrayList<>();
      for (int y = 0; y < h; y++) {
         for (int z = 0; z < d; z++) {
            for (int i = 0; i < w; i++) {
               int x = z % 2 == 0 ? i : w - 1 - i;
               BlockState s = at(x, y, z);
               if (empty(s)) {
                  continue;
               }
               House.Step step = new House.Step(new BlockPos(x, y, z), s, planks(s), null, 0, null, null);
               (s.blocksMotion() && !s.hasProperty(BlockStateProperties.DOUBLE_BLOCK_HALF) && !s.hasProperty(BlockStateProperties.BED_PART) ? solid : rest).add(step);
            }
         }
      }
      solid.addAll(rest);
      return solid;
   }
}
