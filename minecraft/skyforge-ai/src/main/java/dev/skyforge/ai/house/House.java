package dev.skyforge.ai.house;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.level.block.BedBlock;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.ChestBlock;
import net.minecraft.world.level.block.DoorBlock;
import net.minecraft.world.level.block.LadderBlock;
import net.minecraft.world.level.block.RotatedPillarBlock;
import net.minecraft.world.level.block.StairBlock;
import net.minecraft.world.level.block.WallTorchBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.BedPart;
import net.minecraft.world.level.block.state.properties.DoubleBlockHalf;

/**
 * The drawings: every block of a hut, cabin, house, villa or tower, in the order it goes up. The front is at z 0 and
 * looks north; y 0 is the floor, level with the ground outside. Prices are in planks.
 */
public final class House {
   /** One block. {@code other} is what goes there when the proper one can't be paid for; null leaves it out. */
   public record Step(BlockPos at, BlockState state, int price, BlockState other, int otherPrice, BlockPos secondAt, BlockState second) {
   }

   public final String name;
   public final int w, d, floors, top;
   private final boolean porch, flat, stone;
   private final String wood;
   public final Schematic plan;
   private final List<Step> shell = new ArrayList<>(), last = new ArrayList<>();

   private House(String name, int w, int d, int floors, boolean porch, boolean flat, String wood, boolean stone) {
      this.name = name;
      this.w = w;
      this.d = d;
      this.floors = floors;
      this.porch = porch;
      this.flat = flat;
      this.wood = wood;
      this.plan = null;
      this.stone = stone;
      this.top = floors * 4 + (flat ? 1 : d / 2 + 1);
   }

   /** A building from a file, block for block. */
   public House(Schematic s) {
      name = s.name;
      w = s.w;
      d = s.d;
      floors = 0;
      top = s.h - 1;
      porch = flat = stone = false;
      wood = "oak";
      plan = s;
      shell.addAll(s.steps());
   }

   public static House of(String style, String size, String wood, boolean stone) {
      String s = style.toLowerCase(Locale.ROOT);
      int more = size.startsWith("s") ? -2 : size.startsWith("l") || size.startsWith("b") ? 2 : 0;
      House h = s.contains("tower") ? new House("tower", 5 + Math.max(0, more), 5 + Math.max(0, more), more > 0 ? 4 : 3, false, true, wood, stone)
         : s.contains("villa") || s.contains("mansion") ? new House("villa", 13 + more, 9 + more, 2, true, false, wood, stone)
         : s.contains("cabin") || s.contains("cottage") ? new House("cabin", 7 + more, 7 + more, 1, true, false, wood, stone)
         : s.contains("hut") || s.contains("shed") || s.contains("shelter") ? new House("hut", 5 + Math.max(0, more), 5 + Math.max(0, more), 1, false, false, wood, stone)
         : new House("house", 9 + more, 7 + more, 2, true, false, wood, stone);
      h.draw();
      return h;
   }

   public List<Step> steps() {
      List<Step> all = new ArrayList<>(shell);
      all.addAll(last);
      return all;
   }

   private Block wooden(String part) {
      return BuiltInRegistries.BLOCK.get(ResourceLocation.withDefaultNamespace(wood + "_" + part));
   }

   private static Step step(int x, int y, int z, BlockState s, int price, BlockState other, int otherPrice) {
      return new Step(new BlockPos(x, y, z), s, price, other, otherPrice, null, null);
   }

   private void put(int x, int y, int z, BlockState s, int price) {
      shell.add(step(x, y, z, s, price, null, 0));
   }

   private void planks(int x, int y, int z) {
      put(x, y, z, wooden("planks").defaultBlockState(), 1);
   }

   private void wall(int x, int y, int z) {
      if (stone) {
         shell.add(step(x, y, z, Blocks.STONE_BRICKS.defaultBlockState(), -1, wooden("planks").defaultBlockState(), 1));
      } else {
         planks(x, y, z);
      }
   }

   private void log(int x, int y, int z, Direction.Axis axis) {
      Block b = BuiltInRegistries.BLOCK.get(log(wood));
      put(x, y, z, b.defaultBlockState().hasProperty(RotatedPillarBlock.AXIS) ? b.defaultBlockState().setValue(RotatedPillarBlock.AXIS, axis) : b.defaultBlockState(), 4);
   }

   public static ResourceLocation log(String wood) {
      return ResourceLocation.withDefaultNamespace(wood + (wood.equals("crimson") || wood.equals("warped") ? "_stem" : wood.equals("bamboo") ? "_block" : "_log"));
   }

   private void window(int x, int y, int z) {
      shell.add(step(x, y, z, Blocks.GLASS_PANE.defaultBlockState(), -1, wooden("fence").defaultBlockState(), 2));
   }

   private void torch(int x, int y, int z, Direction out) {
      last.add(step(x, y, z, Blocks.WALL_TORCH.defaultBlockState().setValue(WallTorchBlock.FACING, out), 1, null, 0));
   }

   private void draw() {
      int mid = w / 2, deep = d / 2;
      BlockState cobble = Blocks.COBBLESTONE.defaultBlockState(), planks = wooden("planks").defaultBlockState();
      boolean ladder = floors > 1;
      for (int z = 0; z < d; z++) {
         for (int x = 0; x < w; x++) {
            boolean edge = x == 0 || z == 0 || x == w - 1 || z == d - 1;
            if (edge) {
               shell.add(step(x, 0, z, cobble, -1, planks, 1));
            } else {
               planks(x, 0, z);
            }
         }
      }
      for (int f = 0; f < floors; f++) {
         int by = 1 + f * 4;
         for (int y = by; y < by + 3; y++) {
            // round the walls, not back and forth, so it grows like something being built
            for (int[] c : round()) {
               int x = c[0], z = c[1];
               boolean alongX = z == 0 || z == d - 1;
               if ((x == 0 || x == w - 1) && alongX) {
                  log(x, y, z, Direction.Axis.Y);
               } else if (f == 0 && z == 0 && x == mid && y < by + 2) {
                  continue;                        // the doorway
               } else if (y == by + 1 && glazed(alongX ? Math.abs(x - mid) : Math.abs(z - deep), f == 0 && z == 0) && !(ladder && z == d - 1 && x == w - 2)) {
                  window(x, y, z);
               } else {
                  wall(x, y, z);
               }
            }
         }
         for (int[] c : round()) {
            log(c[0], by + 3, c[1], c[1] == 0 || c[1] == d - 1 ? Direction.Axis.X : Direction.Axis.Z);
         }
         if (f < floors - 1 || flat) {
            for (int z = 1; z < d - 1; z++) {
               for (int x = 1; x < w - 1; x++) {
                  if (!(ladder && x == w - 2 && z == d - 2)) {
                     planks(x, by + 3, z);
                  }
               }
            }
         }
         torch(1, by + 2, deep, Direction.EAST);
         torch(w - 2, by + 2, deep, Direction.WEST);
      }
      if (ladder) {
         for (int y = 1; y <= (flat ? floors : floors - 1) * 4; y++) {
            last.add(step(w - 2, y, d - 2, Blocks.LADDER.defaultBlockState().setValue(LadderBlock.FACING, Direction.NORTH), 1, null, 0));
         }
      }
      if (flat) {
         for (int[] c : round()) {
            if ((c[0] + c[1]) % 2 == 0) {
               shell.add(step(c[0], floors * 4 + 1, c[1], cobble, -1, planks, 1));
            }
         }
      } else {
         gable();
      }
      if (porch) {
         BlockState post = wooden("fence").defaultBlockState();
         for (int z = -1; z >= -2; z--) {
            for (int x = 1; x < w - 1; x++) {
               planks(x, 0, z);
            }
         }
         for (int y = 1; y < 3; y++) {
            put(1, y, -2, post, 2);
            put(w - 2, y, -2, post, 2);
         }
         for (int z = -1; z >= -2; z--) {
            for (int x = 1; x < w - 1; x++) {
               put(x, 3, z, wooden("slab").defaultBlockState(), 1);
            }
         }
      }
      BlockState door = wooden("door").defaultBlockState().setValue(DoorBlock.FACING, Direction.SOUTH);
      last.add(new Step(new BlockPos(mid, 1, 0), door, 2, null, 0, new BlockPos(mid, 2, 0), door.setValue(DoorBlock.HALF, DoubleBlockHalf.UPPER)));
      torch(mid - 1, 2, -1, Direction.NORTH);
      torch(mid + 1, 2, -1, Direction.NORTH);
      last.add(step(1, 1, d - 2, Blocks.CRAFTING_TABLE.defaultBlockState(), 4, null, 0));
      last.add(step(2, 1, d - 2, Blocks.CHEST.defaultBlockState().setValue(ChestBlock.FACING, Direction.NORTH), 8, null, 0));
      int by = 1 + (floors - 1) * 4;
      BlockState bed = Blocks.RED_BED.defaultBlockState().setValue(BedBlock.FACING, Direction.SOUTH);
      last.add(new Step(new BlockPos(w - 2, by, 1), bed, -1, null, 0, new BlockPos(w - 2, by, 2), bed.setValue(BedBlock.PART, BedPart.HEAD)));
   }

   private void gable() {
      StairBlock stairs = (StairBlock)wooden("stairs");
      BlockState front = stairs.defaultBlockState().setValue(StairBlock.FACING, Direction.SOUTH), back = front.setValue(StairBlock.FACING, Direction.NORTH);
      for (int k = 0; ; k++) {
         int a = -1 + k, b = d - k, y = floors * 4 + k;
         if (a > b) {
            break;
         }
         if (k > 0) {
            for (int z = a + 1; z < b; z++) {
               for (int x = 0; x < w; x += w - 1) {
                  if (z == d / 2 && k == 2 && d > 5) {
                     window(x, y, z);
                  } else {
                     wall(x, y, z);
                  }
               }
            }
         }
         for (int x = -1; x <= w; x++) {
            if (a == b) {
               put(x, y, a, wooden("slab").defaultBlockState(), 1);
            } else {
               put(x, y, a, front, 1);
               put(x, y, b, back, 1);
            }
         }
      }
   }

   private static boolean glazed(int off, boolean beside) {
      return beside ? off >= 2 && off % 3 != 1 : off == 0 || off % 3 != 1;
   }

   private List<int[]> round() {
      List<int[]> out = new ArrayList<>();
      for (int x = 0; x < w - 1; x++) {
         out.add(new int[]{x, 0});
      }
      for (int z = 0; z < d - 1; z++) {
         out.add(new int[]{w - 1, z});
      }
      for (int x = w - 1; x > 0; x--) {
         out.add(new int[]{x, d - 1});
      }
      for (int z = d - 1; z > 0; z--) {
         out.add(new int[]{0, z});
      }
      return out;
   }
}
