package dev.skyforge.ai.house;

import dev.skyforge.power.PowerSystem;
import dev.skyforge.net.BeamPayload;
import com.google.gson.JsonObject;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.regex.Pattern;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;
import com.mojang.logging.LogUtils;
import net.minecraft.nbt.NbtAccounter;
import net.minecraft.nbt.NbtIo;
import net.minecraft.world.level.storage.LevelResource;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundSource;
import net.minecraft.tags.BlockTags;
import net.minecraft.tags.ItemTags;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.block.BedBlock;
import net.minecraft.world.level.block.GameMasterBlock;
import net.minecraft.world.level.block.entity.BannerBlockEntity;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.entity.SignBlockEntity;
import net.minecraft.world.level.block.entity.SkullBlockEntity;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.LeavesBlock;
import net.minecraft.world.level.block.Rotation;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.common.CommonHooks;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.common.Tags;
import net.neoforged.neoforge.common.util.BlockSnapshot;
import net.neoforged.neoforge.event.EventHooks;
import net.neoforged.neoforge.event.server.ServerStoppedEvent;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;

/**
 * Houses put up by a nano suit's autopilot. It picks level, untouched ground, pays for every block out of the
 * pilot's own things, and fells wild trees when the wood runs out. Nothing anyone built is ever broken.
 */
public final class Builder {
   private static final String KEY = "skyforge_house";
   private static final List<String> WOODS = List.of("dark_oak", "pale_oak", "oak", "spruce", "birch", "jungle", "acacia", "mangrove", "cherry", "bamboo", "crimson", "warped");
   private static final Pattern GROUND = Pattern.compile(".*(stone|sand|dirt|gravel|regolith|rock|terracotta|grass_block|snow|ice|mud|clay|netherrack|basalt|deepslate|podzol|mycelium|granite|diorite|andesite|tuff|calcite|nylium|soil).*"),
      MADE = Pattern.compile(".*(brick|polished|cut_|smooth|chiseled|slab|stairs|wall|cobble|glazed|redstone|lodestone|glowstone|button|plate|path|ore|bricks|pillar|fence|door).*");
   private static final Map<UUID, Job> JOBS = new HashMap<>();

   /** Colours no real beam has: they tell the players' games that a block is about to grow, or has just been taken. */
   public static final int GROW = 0x4E4101, TAKE = 0x4E4102;

   private static final class Job {
      final Set<BlockPos> told = new HashSet<>();
      ServerLevel level;
      BlockPos at;                                 // the middle of the house, on the ground
      Rotation turn;
      House house;
      String style, size, wood;
      boolean stone, paused, replace;
      Schematic plan;
      Map<BlockPos, BlockState> want = Map.of();
      int cell, cells, x0, z0, wide, deep, high, low;
      int more, purse, placed, total, clock, passes, dry;
      final ArrayDeque<BlockPos> logs = new ArrayDeque<>();
      final ArrayDeque<House.Step> todo = new ArrayDeque<>(), lacking = new ArrayDeque<>();
      final Map<Item, Integer> lack = new LinkedHashMap<>();
      final Set<BlockPos> tried = new HashSet<>();
      BlockPos look, stand;

      /** The next place to look at while clearing, from the top down. */
      BlockPos spot() {
         int layer = wide * deep, y = high - cell / layer, i = cell % layer;
         return new BlockPos(x0 + i % wide, y, z0 + i / wide);
      }

      BlockState wanted(BlockPos p) {
         return plan != null ? plan.at(p.getX(), p.getY(), p.getZ()) : want.getOrDefault(p, Blocks.AIR.defaultBlockState());
      }

      BlockPos real(BlockPos p) {
         return at.offset(new BlockPos(p.getX() - house.w / 2, p.getY(), p.getZ() - house.d / 2).rotate(turn));
      }
   }

   private Builder() {
   }

   public static void listen() {
      NeoForge.EVENT_BUS.addListener((PlayerTickEvent.Post e) -> {
         if (e.getEntity() instanceof ServerPlayer p) {
            Job j = JOBS.get(p.getUUID());
            if (j != null && !j.paused) {
               work(p, j);
            }
         }
      });
      NeoForge.EVENT_BUS.addListener((ServerStoppedEvent e) -> JOBS.clear());
   }

   // ---- orders ----

   public static String asked(ServerPlayer p, String what, String size, String material, int count) {
      Job j = JOBS.get(p.getUUID());
      String w = what.toLowerCase(Locale.ROOT);
      if (w.equals("pause")) {
         if (j != null && !j.paused) {
            j.paused = true;
            save(p, j);
            return "Building paused at " + percent(j) + " percent.";
         }
         return "Nothing is being built.";
      }
      if (w.equals("cancel")) {
         if (j == null && !p.getPersistentData().contains(KEY)) {
            return "Nothing is being built.";
         }
         if (j != null) {
            refund(p, j);
         }
         JOBS.remove(p.getUUID());
         p.getPersistentData().remove(KEY);
         tell(p, null, "off", "");
         return "The build is dropped. What stands stays standing.";
      }
      String no = refuse(p);
      if (no != null) {
         return no;
      }
      if (w.equals("continue")) {
         j = j != null ? j : load(p);
         if (j == null) {
            return "There is no unfinished house.";
         }
         if (j.level != p.serverLevel()) {
            return "The unfinished " + j.house.name + " is in another dimension.";
         }
         j.paused = false;
         JOBS.put(p.getUUID(), j);
         tell(p, j, "go", "");
         return "Back to work on the " + j.house.name + " at " + j.at.getX() + ", " + j.at.getZ() + ".";
      }
      if (j != null) {
         return "I'm still on the " + j.house.name + ", " + percent(j) + " percent done. Say continue, or cancel it first.";
      }
      Job n = new Job();
      n.level = p.serverLevel();
      n.style = w.isEmpty() ? "house" : w;
      n.size = size.toLowerCase(Locale.ROOT);
      String m = material.toLowerCase(Locale.ROOT).replace(' ', '_');
      n.stone = m.contains("stone") || m.contains("brick");
      n.wood = WOODS.stream().filter(m::contains).findFirst().orElseGet(() -> handy(p));
      if (BuiltInRegistries.BLOCK.get(House.log(n.wood)) == Blocks.AIR) {
         n.wood = "oak";
      }
      n.more = Mth.clamp(count, 1, 10) - 1;
      n.house = House.of(n.style, n.size, n.wood, n.stone);
      if (!settle(p, n)) {
         return "I can't find level, untouched ground for a " + n.house.name + " near here. Take me somewhere flatter" + (n.style.equals("hut") ? "." : ", or ask for a hut.");
      }
      JOBS.put(p.getUUID(), n);
      save(p, n);
      int need = need(n), have = p.isCreative() ? need : wealth(p);
      String said = "Building " + (!n.stone && n.wood.matches("[aeiou].*") ? "an " : "a ") + (n.stone ? "stone and " : "") + n.wood.replace('_', ' ') + " " + n.house.name + ", " + n.house.w + " by " + n.house.d
         + ", at " + n.at.getX() + ", " + n.at.getZ() + "." + (n.more > 0 ? " Then " + n.more + " more." : "")
         + (have < need ? " That is about " + (need + 3) / 4 + " logs; I'll fell trees for what you don't have." : "");
      tell(p, n, "go", "");
      return said + (n.stone && !p.isCreative() ? " I use the stone you carry; where that runs out the walls are wood." : "");
   }

   private static final Map<UUID, StringBuilder> SENT = new HashMap<>();

   /** A building from a file, in pieces small enough for the network; the last piece says where. */
   public static String drawn(ServerPlayer p, JsonObject o) {
      int part = o.get("part").getAsInt(), parts = o.get("parts").getAsInt();
      if (part == 0) {
         SENT.put(p.getUUID(), new StringBuilder());
      }
      StringBuilder all = SENT.get(p.getUUID());
      if (all == null || all.length() > 24_000_000) {
         SENT.remove(p.getUUID());
         return "That schematic is too big to send.";
      }
      all.append(o.get("data").getAsString());
      if (part < parts - 1) {
         return "";
      }
      SENT.remove(p.getUUID());
      String no = refuse(p);
      if (no != null) {
         return no;
      }
      Job was = JOBS.get(p.getUUID());
      if (was != null) {
         return "I'm still on the " + was.house.name + ", " + percent(was) + " percent done. Say continue, or cancel it first.";
      }
      Schematic s;
      CompoundTag tag;
      try {
         tag = NbtIo.readCompressed(new ByteArrayInputStream(Base64.getDecoder().decode(all.toString())), NbtAccounter.create(400_000_000L));
         s = Schematic.read(tag);
      } catch (Exception e) {
         return "That schematic arrived damaged. Try again.";
      }
      String wrong = s.wrong();
      if (wrong != null) {
         return wrong;
      }
      Job n = new Job();
      n.level = p.serverLevel();
      n.style = "schematic";
      n.size = "";
      n.wood = "oak";
      n.plan = s;
      n.house = new House(s);
      if (o.get("here").getAsBoolean()) {
         n.at = new BlockPos(o.get("x").getAsInt(), o.get("y").getAsInt(), o.get("z").getAsInt());
         n.turn = Rotation.values()[Math.floorMod(o.get("turn").getAsInt(), 4)];
         n.replace = o.get("replace").getAsBoolean();
         if (n.at.distSqr(p.blockPosition()) > 200 * 200 || n.at.getY() < n.level.getMinBuildHeight() || n.at.getY() + s.h > n.level.getMaxBuildHeight()) {
            return s.name + " doesn't fit there: it would go out of the world or too far away.";
         }
         lay(n);
      } else if (!settle(p, n)) {
         return "I can't find level, untouched ground for " + s.name + " near here. Open Schematics in the game and put it where you want it.";
      }
      try {
         Files.createDirectories(file(p).getParent());
         NbtIo.writeCompressed(tag, file(p));
      } catch (IOException e) {
         LogUtils.getLogger().warn("[Skyforge] the schematic could not be kept for later", e);
      }
      JOBS.put(p.getUUID(), n);
      save(p, n);
      tell(p, n, "go", "");
      String said = "Building " + s.name + ", " + n.total + " blocks, at " + n.at.getX() + ", " + n.at.getZ() + ".";
      if (!p.isCreative()) {
         Map<Item, Integer> need = s.needs();
         String list = String.join(", ", need.entrySet().stream().filter(e -> p.getInventory().countItem(e.getKey()) < e.getValue()).limit(6)
            .map(e -> e.getValue() - p.getInventory().countItem(e.getKey()) + " " + e.getKey().getDescription().getString()).toList());
         said += list.isEmpty() ? " You have everything for it." : " You are short of " + list + ". I shape wooden parts from any logs; the rest I need from you.";
      }
      return said;
   }

   private static Path file(ServerPlayer p) {
      return p.server.getWorldPath(LevelResource.ROOT).resolve("skyforge_builds").resolve(p.getUUID() + ".nbt");
   }

   private static String refuse(ServerPlayer p) {
      Suit suit = SuitHelper.active(p);
      return suit == null || !suit.nano() ? "Only a nano suit's autopilot can build. Put on Nova, Tempest, Umbra or Apogee."
         : !SuitHelper.powered(p) || !SuitHelper.fullSet(p, suit) ? "I need the whole nano suit on, with a working core."
         : !dev.skyforge.ai.gear.Gear.has(p, "autopilot_module") ? "This suit needs an Autopilot Module to build by itself. Craft one and use it while wearing the suit."
         : !dev.skyforge.ai.gear.FlightStyle.kept(p, dev.skyforge.ai.gear.FlightStyle.BUILD) ? "Building is switched off. Turn it on in the Suit menu, on the Auto page."
         : p.isSpectator() || !p.mayBuild() ? "They can't place blocks in this game mode." : null;
   }

   private static int percent(Job j) {
      return Math.min(99, 100 * j.placed / Math.max(1, j.total));
   }

   private static void tell(ServerPlayer p, Job j, String stage, String say) {
      JsonObject o = new JsonObject();
      o.addProperty("t", "site");
      o.addProperty("stage", stage);
      o.addProperty("say", say);
      if (j != null) {
         BlockPos s = j.stand == null ? j.at.above(8) : j.stand, l = j.look == null ? j.at : j.look;
         o.addProperty("doing", j.logs.isEmpty() ? (j.cell >= j.cells ? "building the " + j.house.name + ", " + percent(j) + "%" : "clearing the ground") : "felling a tree");
         for (int i = 0; i < 6; i++) {
            o.addProperty("xyzabc".substring(i, i + 1), new int[]{s.getX(), s.getY(), s.getZ(), l.getX(), l.getY(), l.getZ()}[i]);
         }
      }
      Forge.send(p, o);
   }

   // ---- where ----

   private static boolean loose(BlockState s) {
      return s.isAir() || s.canBeReplaced() && s.getFluidState().isEmpty() || s.is(BlockTags.FLOWERS) || s.is(BlockTags.SAPLINGS) || s.is(Blocks.BROWN_MUSHROOM) || s.is(Blocks.RED_MUSHROOM);
   }

   private static boolean wildLeaf(BlockState s) {
      return s.getBlock() instanceof LeavesBlock && !s.getValue(LeavesBlock.PERSISTENT);
   }

   private static boolean ground(BlockState s) {
      String path = BuiltInRegistries.BLOCK.getKey(s.getBlock()).getPath();
      return !s.hasBlockEntity() && s.getFluidState().isEmpty() && GROUND.matcher(path).matches() && !MADE.matcher(path).matches();
   }

   /** The ground's height in a column, or MIN_VALUE where there is water or something somebody made. */
   private static int column(ServerLevel l, int x, int z, int[] tree) {
      BlockPos.MutableBlockPos m = new BlockPos.MutableBlockPos(x, l.getHeight(Heightmap.Types.WORLD_SURFACE, x, z), z);
      for (int i = 0; i < 40 && m.getY() > l.getMinBuildHeight(); i++) {
         m.move(Direction.DOWN);
         BlockState s = l.getBlockState(m);
         if (ground(s) && !s.is(Blocks.SNOW)) {
            return m.getY();
         }
         if (wildLeaf(s)) {
            tree[1]++;
         } else if (s.is(BlockTags.LOGS)) {
            tree[0]++;
         } else if (!loose(s) && !s.is(Blocks.SNOW)) {
            return Integer.MIN_VALUE;
         }
      }
      return Integer.MIN_VALUE;
   }

   private static boolean settle(ServerPlayer p, Job j) {
      ServerLevel l = j.level;
      if (l.dimensionType().hasCeiling()) {
         return false;
      }
      double best = 1e9, look = Math.toRadians(p.getYRot() + 90);
      int half = Math.max(j.house.w, j.house.d) / 2 + 2;
      for (int far = half + 5; far <= half + 45; far += 5) {
         for (int k = 0; k < 14; k++) {
            double a = look + (k + 1) / 2 * (k % 2 == 0 ? -1 : 1) * Math.PI / 7;
            int cx = p.getBlockX() + (int)Math.round(Math.cos(a) * far), cz = p.getBlockZ() + (int)Math.round(Math.sin(a) * far);
            Direction toward = Direction.getNearest(p.getX() - cx, 0, p.getZ() - cz);
            Rotation turn = toward == Direction.EAST ? Rotation.CLOCKWISE_90 : toward == Direction.SOUTH ? Rotation.CLOCKWISE_180 : toward == Direction.WEST ? Rotation.COUNTERCLOCKWISE_90 : Rotation.NONE;
            boolean across = toward.getAxis() == Direction.Axis.X;
            int hx = (across ? j.house.d : j.house.w) / 2 + 3, hz = (across ? j.house.w : j.house.d) / 2 + 3;
            if (!l.hasChunksAt(cx - hx, cz - hz, cx + hx, cz + hz) || !l.getWorldBorder().isWithinBounds(new BlockPos(cx, 64, cz))) {
               continue;
            }
            int[] tree = new int[2], heights = new int[(2 * hx + 1) * (2 * hz + 1)];
            int n = 0;
            for (int x = cx - hx; x <= cx + hx && n >= 0; x++) {
               for (int z = cz - hz; z <= cz + hz; z++) {
                  int y = column(l, x, z, tree);
                  if (y == Integer.MIN_VALUE) {
                     n = -1;
                     break;
                  }
                  heights[n++] = y;
               }
            }
            if (n < 0 || tree[0] > 0 && tree[1] < 4) {
               continue;                            // logs with no wild leaves: someone's cabin
            }
            Arrays.sort(heights);
            int y = heights[n / 2], uneven = heights[n - 1] - heights[0];
            double score = uneven * 5 + far * 0.6 + tree[0] * 0.4 + Math.abs(y - p.getY()) * 0.3 + k * 0.4;
            if (uneven <= 6 && y + j.house.top + 4 < l.getMaxBuildHeight() && score < best) {
               best = score;
               j.at = new BlockPos(cx, y, cz);
               j.turn = turn;
            }
         }
         if (best < far * 0.6 + 6) {
            break;                                  // further away can only be worse
         }
      }
      if (best > 1e8) {
         return false;
      }
      lay(j);
      return true;
   }

   /** Everything to do on the chosen spot. What is there already is not done twice. */
   private static void lay(Job j) {
      j.todo.clear();
      j.lacking.clear();
      j.lack.clear();
      j.cell = 0;
      if (j.plan != null) {
         j.house = new House(j.plan);
         j.x0 = j.z0 = 0;
         j.wide = j.plan.w;
         j.deep = j.plan.d;
         j.high = j.plan.h - 1;
         j.cells = j.wide * j.deep * j.plan.h;
         j.todo.addAll(j.house.steps());
         j.total = j.todo.size();
         j.placed = 0;
         return;
      }
      j.house = House.of(j.style, j.size, j.wood, j.stone);
      j.x0 = -1;
      j.z0 = -3;
      j.wide = j.house.w + 2;
      j.deep = j.house.d + 4;
      j.high = j.house.top + 7;
      j.cells = j.wide * j.deep * j.high;           // down to just above the ground
      j.want = new HashMap<>();
      for (House.Step s : j.house.steps()) {
         j.want.put(s.at(), s.state());
         if (s.secondAt() != null) {
            j.want.put(s.secondAt(), s.second());
         }
      }
      BlockState cobble = Blocks.COBBLESTONE.defaultBlockState(), planks = BuiltInRegistries.BLOCK.get(ResourceLocation.withDefaultNamespace(j.wood + "_planks")).defaultBlockState();
      for (int z = 0; z < j.house.d; z++) {
         for (int x = 0; x < j.house.w; x++) {
            if (x == 0 || z == 0 || x == j.house.w - 1 || z == j.house.d - 1) {
               for (int y = -1; y > -8 && !solid(j, new BlockPos(x, y, z)); y--) {
                  j.todo.add(new House.Step(new BlockPos(x, y, z), cobble, -1, planks, 1, null, null));
               }
            }
         }
      }
      j.todo.addAll(j.house.steps());
      j.total = j.todo.size();
      j.placed = 0;
   }

   private static boolean solid(Job j, BlockPos at) {
      BlockPos p = j.real(at);
      return j.level.getBlockState(p).isSolidRender(j.level, p);
   }

   // ---- what it costs ----

   private static int planksIn(ItemStack s) {
      return s.is(ItemTags.PLANKS) ? 1 : s.is(ItemTags.LOGS) ? 4 : 0;
   }

   private static int wealth(ServerPlayer p) {
      return p.getInventory().items.stream().mapToInt(s -> planksIn(s) * s.getCount()).sum();
   }

   /** The wood they carry most of, else the kind that grows nearest. */
   private static String handy(ServerPlayer p) {
      Map<String, Integer> count = new HashMap<>();
      for (ItemStack s : p.getInventory().items) {
         if (planksIn(s) > 0) {
            String path = BuiltInRegistries.ITEM.getKey(s.getItem()).getPath();
            WOODS.stream().filter(path::contains).findFirst().ifPresent(w -> count.merge(w, planksIn(s) * s.getCount(), Integer::sum));
         }
      }
      return count.entrySet().stream().max(Map.Entry.comparingByValue()).map(Map.Entry::getKey).orElseGet(() -> {
         BlockPos tree = tree(p.serverLevel(), p.blockPosition(), Set.of());
         String path = tree == null ? "" : BuiltInRegistries.BLOCK.getKey(p.serverLevel().getBlockState(tree).getBlock()).getPath();
         return WOODS.stream().filter(path::contains).findFirst().orElse("oak");
      });
   }

   private static int need(Job j) {
      return j.todo.stream().mapToInt(s -> Math.max(s.price(), s.otherPrice())).sum() - j.purse;
   }

   private static boolean take(ServerPlayer p, java.util.function.Predicate<ItemStack> which) {
      for (ItemStack s : p.getInventory().items) {
         if (!s.isEmpty() && which.test(s)) {
            s.shrink(1);
            return true;
         }
      }
      return false;
   }

   private static boolean pay(ServerPlayer p, Job j, int planks) {
      while (j.purse < planks) {
         if (take(p, s -> s.is(ItemTags.PLANKS))) {
            j.purse++;
         } else if (take(p, s -> s.is(ItemTags.LOGS))) {
            j.purse += 4;
         } else {
            return false;
         }
      }
      j.purse -= planks;
      return true;
   }

   private static void give(ServerPlayer p, ItemStack s) {
      if (!s.isEmpty() && !p.getInventory().add(s)) {
         p.drop(s, false);
      }
   }

   private static void refund(ServerPlayer p, Job j) {
      Block planks = BuiltInRegistries.BLOCK.get(ResourceLocation.withDefaultNamespace(j.wood + "_planks"));
      while (j.purse > 0 && !p.isCreative()) {
         int n = Math.min(64, j.purse);
         give(p, new ItemStack(planks, n));
         j.purse -= n;
      }
      j.purse = 0;
   }

   // ---- the work ----

   private static void work(ServerPlayer p, Job j) {
      j.clock++;
      if (j.clock % 200 == 0) {
         save(p, j);
      }
      if (p.serverLevel() != j.level || !p.isAlive()) {
         halt(p, j, "I've lost sight of the building site, so the " + j.house.name + " waits. Say continue when we're back.");
         return;
      }
      String no = refuse(p);
      if (no != null) {
         halt(p, j, "The nano suit is off, so the " + j.house.name + " waits. Say continue to go on.");
         return;
      }
      if (!j.logs.isEmpty()) {
         fell(p, j);
      } else {
         raise(p, j);
      }
      if (JOBS.get(p.getUUID()) == j && !j.paused && j.clock % 5 == 0) {
         tell(p, j, "go", "");
      }
   }

   private static void halt(ServerPlayer p, Job j, String why) {
      j.paused = true;
      save(p, j);
      tell(p, null, "off", why);
   }

   private static boolean near(ServerPlayer p, BlockPos b, double most) {
      return p.position().distanceTo(Vec3.atCenterOf(b)) < most;
   }

   private static void raise(ServerPlayer p, Job j) {
      double a = j.clock * 0.012, r = Math.max(j.house.w, j.house.d) / 2.0 + 5;
      int high = j.look == null ? 5 : Mth.clamp(j.look.getY() - j.at.getY(), 0, 250) + 4;
      j.stand = j.at.offset((int)Math.round(Math.cos(a) * r), high, (int)Math.round(Math.sin(a) * r));
      if (!near(p, j.at.atY(p.getBlockY()), r + 22) || Math.abs(p.getY() - j.at.getY() - high) > 40) {
         return;                                    // still on the way
      }
      for (int looked = 0; j.cell < j.cells && looked < 4000; looked++) {
         BlockPos cell = j.spot(), b = j.real(cell);
         BlockState s = j.level.getBlockState(b), want = j.wanted(cell);
         if (s.isAir() || !Schematic.empty(want) && (j.plan != null || already(s, want))) {
            j.cell++;                               // empty, or the block that goes here takes its place
            continue;
         }
         if (j.plan != null && want.is(Blocks.STRUCTURE_VOID)) {
            j.cell++;                               // the drawing leaves this to what is there
            continue;
         }
         if (!mine(p, j, b, s)) {
            return;
         }
         if (j.clock % 2 == 0 && j.total < 3000) {
            return;
         }
         j.cell++;
         if (!s.getFluidState().isEmpty() && !s.blocksMotion()) {
            j.level.setBlock(b, Blocks.AIR.defaultBlockState(), 2 | 16);
         } else if (!dig(p, j, b, s)) {
            halt(p, j, "I'm not allowed to dig at " + b.getX() + ", " + b.getZ() + ".");
         }
         return;
      }
      if (j.cell < j.cells || j.clock % 2 != 0) {
         return;
      }
      int fast = Mth.clamp(j.total / 1200, 1, 8);    // a castle goes up with both hands
      ahead(p, j, fast * 5);
      for (int looked = 0; looked < 400 && fast > 0; looked++) {
         House.Step s = j.todo.peek();
         if (s == null) {
            done(p, j);
            return;
         }
         BlockPos b = j.real(s.at());
         BlockState now = j.level.getBlockState(b);
         if (j.plan != null ? now.equals(s.state().rotate(j.level, b, j.turn))
            : already(now, s.state()) || s.other() != null && now.is(s.other().getBlock())) {
            j.todo.poll();
            j.placed++;
            continue;
         }
         j.look = b;
         place(p, j, s, b, now);
         fast--;
         if (j.paused || !j.logs.isEmpty()) {
            return;
         }
      }
   }

   private static boolean already(BlockState now, BlockState want) {
      return now.is(want.getBlock()) || want.is(BlockTags.BEDS) && now.is(BlockTags.BEDS);
   }

   /** May this be taken out of the way? If not, the work stops and says what is there. */
   private static boolean mine(ServerPlayer p, Job j, BlockPos b, BlockState s) {
      if (!s.hasBlockEntity() && (j.replace && s.getDestroySpeed(j.level, b) >= 0 || loose(s) || ground(s) || wildLeaf(s) || s.is(BlockTags.LOGS)
         || s.is(Blocks.SNOW) || !s.getFluidState().isEmpty() && !s.blocksMotion())) {
         return true;
      }
      halt(p, j, s.getBlock().getName().getString() + " is standing in the way at " + b.getX() + ", " + b.getY() + ", " + b.getZ() + ". I won't break that"
         + (s.hasBlockEntity() || j.replace || j.plan == null ? "." : " unless you turn Replace on.") + " Move it and say continue, or cancel.");
      return false;
   }

   /** One block of a drawing, exactly as drawn. */
   private static void exact(ServerPlayer p, Job j, House.Step s, BlockPos b, BlockState now) {
      BlockState put = s.state();
      if (now.is(put.getBlock()) && Schematic.amount(now) == Schematic.amount(put)) {
         j.level.setBlock(b, put.rotate(j.level, b, j.turn), 2 | 16);      // right block, turned wrong
         skip(j);
         return;
      }
      if (!now.isAir() && !mine(p, j, b, now)) {
         return;
      }
      ItemStack paid = ItemStack.EMPTY;
      int planks = 0;
      if (p.isCreative()) {
         if (put.getBlock() instanceof GameMasterBlock && !p.canUseGameMasterBlocks()) {
            skip(j);
            return;
         }
      } else if (!Schematic.comesWith(put)) {
         Item item = Schematic.item(put);
         int n = Schematic.amount(put);
         if (item == Items.AIR) {
            skip(j);                                // fire, portals: nothing you could carry
            return;
         }
         boolean have = p.getInventory().countItem(item) >= n;
         if (have && item != Items.WATER_BUCKET) {
            p.getInventory().clearOrCountMatchingItems(i -> i.is(item), n, p.inventoryMenu.getCraftSlots());
            paid = new ItemStack(item, n);
            if (item == Items.LAVA_BUCKET) {
               give(p, new ItemStack(Items.BUCKET));
            }
         } else if (!have && s.price() >= 0) {
            if (!pay(p, j, s.price())) {
               if (tree(j.level, j.at, j.tried) != null) {
                  fetch(p, j);
                  return;
               }
               lacking(j, item, n);
               return;
            }
            planks = s.price();
         } else if (!have) {
            lacking(j, item, n);
            return;
         }
      } else if (j.lacking.stream().anyMatch(k -> k.at().distManhattan(s.at()) == 1 && k.state().is(put.getBlock()))) {
         j.lacking.add(j.todo.poll());              // half a door is no use without the other
         return;
      }
      String no = p.mayInteract(j.level, b) ? null : "allowed";
      boolean blocked = no == null && put.blocksMotion() && !j.level.getEntitiesOfClass(LivingEntity.class, new AABB(b)).isEmpty();
      if (no == null && !blocked) {
         BlockSnapshot before = BlockSnapshot.create(j.level.dimension(), j.level, b);
         if (!now.isAir() && !p.isCreative() && now.getFluidState().isEmpty()) {
            Block.getDrops(now, j.level, b, null, p, new ItemStack(Items.IRON_PICKAXE)).forEach(k -> give(p, k));
         }
         BlockState turned = put.rotate(j.level, b, j.turn);
         j.level.setBlock(b, turned, 2 | 16);
         if (EventHooks.onBlockPlace(p, before, Direction.UP)) {
            before.restore(2);
            no = "allowed";
         } else {
            fill(p, j, s.at(), b);
            j.dry = 0;
            skip(j);
            var sound = turned.getSoundType(j.level, b, p);
            j.level.playSound(null, b, sound.getPlaceSound(), SoundSource.BLOCKS, 0.6F, sound.getPitch() * 0.9F);
            return;
         }
      }
      give(p, paid);
      j.purse += planks;
      if (blocked) {
         j.todo.add(j.todo.poll());
         if (++j.dry > j.todo.size() + 200) {
            halt(p, j, "Something is standing where " + j.house.name + " has to go. Say continue when it has moved.");
         }
      } else {
         halt(p, j, "I'm not allowed to build at " + b.getX() + ", " + b.getZ() + ".");
      }
   }

   private static void skip(Job j) {
      j.todo.poll();
      j.placed++;
   }

   private static void lacking(Job j, Item item, int n) {
      j.lack.merge(item, n, Integer::sum);
      j.lacking.add(j.todo.poll());
   }

   /** Writing on signs and patterns on banners for everyone; what is inside chests only in creative. */
   private static void fill(ServerPlayer p, Job j, BlockPos cell, BlockPos b) {
      CompoundTag nbt = j.plan.extra.get(j.plan.index(cell.getX(), cell.getY(), cell.getZ()));
      BlockEntity e = nbt == null ? null : j.level.getBlockEntity(b);
      if (e == null || !(e instanceof SignBlockEntity || e instanceof BannerBlockEntity || e instanceof SkullBlockEntity || p.isCreative())
         || e.onlyOpCanSetNbt() && !p.canUseGameMasterBlocks()) {
         return;
      }
      try {
         e.loadWithComponents(nbt, j.level.registryAccess());
         e.setChanged();
         j.level.sendBlockUpdated(b, e.getBlockState(), e.getBlockState(), 2);
      } catch (RuntimeException x) {
         LogUtils.getLogger().warn("[Skyforge] what a block held could not be copied", x);
      }
   }

   private static void place(ServerPlayer p, Job j, House.Step s, BlockPos b, BlockState now) {
      if (j.plan != null) {
         exact(p, j, s, b, now);
         return;
      }
      if (!loose(now) && !ground(now) && !wildLeaf(now) && !now.is(BlockTags.LOGS)) {
         if (now.getFluidState().isEmpty()) {
            j.todo.poll();                          // theirs: build round it
            j.placed++;
            return;
         }
      }
      BlockState put = s.state();
      if (!p.isCreative()) {
         Block want = put.getBlock();
         boolean bed = put.is(BlockTags.BEDS);
         if (bed) {
            ItemStack own = p.getInventory().items.stream().filter(i -> i.is(ItemTags.BEDS)).findFirst().orElse(ItemStack.EMPTY);
            if (own.getItem() instanceof BlockItem i && i.getBlock() instanceof BedBlock) {
               place(p, j, s, b, now, i.getBlock().withPropertiesOf(put), i.getBlock().withPropertiesOf(s.second()));
               own.shrink(1);
            } else {
               j.todo.poll();
               j.placed++;
            }
            return;
         }
         boolean paid = take(p, i -> i.is(want.asItem()))
            || want == Blocks.COBBLESTONE && take(p, i -> i.is(ItemTags.STONE_CRAFTING_MATERIALS) || i.is(Items.STONE))
            || want == Blocks.STONE_BRICKS && take(p, i -> i.is(Items.STONE) || i.is(ItemTags.STONE_CRAFTING_MATERIALS))
            || want == Blocks.GLASS_PANE && take(p, i -> i.is(Tags.Items.GLASS_PANES_COLORLESS) || i.is(Items.GLASS));
         if (!paid) {
            int price = s.price();
            if (price < 0) {
               put = s.other();
               price = s.otherPrice();
            }
            if (!pay(p, j, price)) {
               fetch(p, j);
               return;
            }
         }
      }
      place(p, j, s, b, now, put, s.second());
   }

   private static void place(ServerPlayer p, Job j, House.Step s, BlockPos b, BlockState now, BlockState put, BlockState second) {
      AABB box = new AABB(b);
      if (!put.getCollisionShape(j.level, b).isEmpty() && !j.level.getEntitiesOfClass(LivingEntity.class, box).isEmpty()) {
         refundStep(p, j, s, put);
         j.todo.add(j.todo.poll());                 // somebody is standing there; come back to it
         if (++j.dry > j.todo.size() + 200) {
            halt(p, j, "Something is standing where the " + j.house.name + " has to go. Say continue when it has moved.");
         }
         return;
      }
      j.dry = 0;
      if (!p.mayInteract(j.level, b)) {
         refundStep(p, j, s, put);
         halt(p, j, "I'm not allowed to build at " + b.getX() + ", " + b.getZ() + ".");
         return;
      }
      if (ground(now) && !p.isCreative()) {
         give(p, new ItemStack(now.getBlock().asItem()));
      }
      BlockSnapshot before = BlockSnapshot.create(j.level.dimension(), j.level, b);
      BlockState turned = put.rotate(j.level, b, j.turn);
      j.level.setBlock(b, s.secondAt() == null ? Block.updateFromNeighbourShapes(turned, j.level, b) : turned, s.secondAt() == null ? 3 : 2 | 16);
      if (EventHooks.onBlockPlace(p, before, Direction.UP)) {
         before.restore(2);
         refundStep(p, j, s, put);
         halt(p, j, "I'm not allowed to build at " + b.getX() + ", " + b.getZ() + ".");
         return;
      }
      if (s.secondAt() != null) {
         BlockPos c = j.real(s.secondAt());
         j.level.setBlock(c, second.rotate(j.level, c, j.turn), 3);
      }
      j.todo.poll();
      j.placed++;
      var sound = turned.getSoundType(j.level, b, p);
      j.level.playSound(null, b, sound.getPlaceSound(), SoundSource.BLOCKS, 0.7F, sound.getPitch() * 0.9F);
   }

   private static void refundStep(ServerPlayer p, Job j, House.Step s, BlockState put) {
      if (!p.isCreative()) {
         if (put == s.state() && s.price() < 0) {
            give(p, new ItemStack(put.getBlock().asItem()));
         } else {
            j.purse += Math.max(0, put == s.state() ? s.price() : s.otherPrice());
         }
      }
   }

   /** The next few blocks start to grow before they are there. */
   private static void ahead(ServerPlayer p, Job j, int most) {
      if (j.told.size() > 400) {
         j.told.clear();
      }
      for (House.Step s : j.todo) {
         if (most-- <= 0) {
            break;
         }
         BlockPos b = j.real(s.at());
         BlockState put = s.state().rotate(j.level, b, j.turn);
         if (!j.told.add(b) || put.isAir() || j.level.getBlockState(b).is(put.getBlock())) {
            continue;
         }
         var shape = put.getShape(j.level, b);
         AABB box = shape.isEmpty() ? new AABB(0.2, 0, 0.2, 0.8, 0.8, 0.8) : shape.bounds();
         int size = side(box.getXsize()) + 17 * side(box.getYsize()) + 289 * side(box.getZsize());
         PowerSystem.broadcast(p, new BeamPayload(glove(p), box.getCenter().add(Vec3.atLowerCornerOf(b)), GROW, size, false));
      }
   }

   private static int side(double blocks) {
      return Mth.clamp((int)Math.round(blocks * 16), 1, 16);
   }

   private static Vec3 glove(ServerPlayer p) {
      Vec3 side = new Vec3(-Mth.sin(p.yBodyRot * Mth.DEG_TO_RAD), 0, Mth.cos(p.yBodyRot * Mth.DEG_TO_RAD)), right = side.yRot(-Mth.HALF_PI);
      return p.position().add(0, 1.25, 0).add(right.scale(0.36)).add(side.scale(0.6));
   }

   private static boolean dig(ServerPlayer p, Job j, BlockPos b, BlockState s) {
      if (!p.mayInteract(j.level, b) || CommonHooks.fireBlockBreak(j.level, p.gameMode.getGameModeForPlayer(), p, b, s).isCanceled()) {
         return false;
      }
      if (!p.isCreative()) {
         if (s.is(BlockTags.LOGS)) {
            j.purse += 4;
         } else if (ground(s)) {
            give(p, new ItemStack(s.getBlock().asItem()));
         }
      }
      j.look = b;
      j.level.destroyBlock(b, wildLeaf(s) && !p.isCreative(), p);
      PowerSystem.broadcast(p, new BeamPayload(glove(p), Vec3.atCenterOf(b), TAKE, 1, false));
      return true;
   }

   private static void done(ServerPlayer p, Job j) {
      if (j.lacking.stream().anyMatch(s -> p.getInventory().countItem(Schematic.item(s.state())) >= Schematic.amount(s.state()) && !Schematic.comesWith(s.state()))) {
         j.todo.addAll(j.lacking);                  // they have been filling the inventory meanwhile
         j.lacking.clear();
         j.lack.clear();
         return;
      }
      if (!j.lacking.isEmpty()) {
         String list = String.join(", ", j.lack.entrySet().stream().sorted((a, b) -> b.getValue() - a.getValue()).limit(8).map(e -> e.getValue() + " " + e.getKey().getDescription().getString()).toList());
         j.todo.addAll(j.lacking);
         j.lacking.clear();
         j.lack.clear();
         halt(p, j, "Everything I have the blocks for is in place. " + j.house.name + " still needs " + list + ". Put them in the inventory and say continue.");
         return;
      }
      if (j.passes++ < 2) {                         // a creeper may have been at it meanwhile
         List<House.Step> again = new ArrayList<>();
         for (House.Step s : j.house.steps()) {
            BlockState now = j.level.getBlockState(j.real(s.at()));
            if (now.isAir() && !((s.state().is(BlockTags.BEDS) || j.plan != null && Schematic.item(s.state()) == Items.AIR || s.state().getBlock() instanceof GameMasterBlock) && !(p.isCreative() && !(s.state().getBlock() instanceof GameMasterBlock)))) {
               again.add(s);
            }
         }
         if (!again.isEmpty()) {
            j.todo.addAll(again);
            j.placed -= again.size();
            return;
         }
      }
      if (j.plan != null && j.plan.old) {
         for (House.Step s : j.house.steps()) {
            BlockPos b = j.real(s.at());
            BlockState now = j.level.getBlockState(b), joined = Block.updateFromNeighbourShapes(now, j.level, b);
            if (joined != now && joined.is(now.getBlock())) {
               j.level.setBlock(b, joined, 2 | 16);
            }
         }
      }
      refund(p, j);
      String said = (j.plan != null ? j.house.name : "The " + j.house.name) + " is finished, at " + j.at.getX() + ", " + j.at.getZ() + ".";
      if (j.more > 0) {
         Job n = new Job();
         n.level = j.level;
         n.style = j.style;
         n.size = j.size;
         n.wood = j.wood;
         n.stone = j.stone;
         n.more = j.more - 1;
         n.house = j.house;
         if (settle(p, n)) {
            JOBS.put(p.getUUID(), n);
            save(p, n);
            tell(p, n, "go", said + " On to the next one, " + (n.more + 1) + " to go.");
            return;
         }
         said += " There is no more level ground near here for the others.";
      }
      JOBS.remove(p.getUUID());
      p.getPersistentData().remove(KEY);
      tell(p, null, "done", said + " I'll keep watch round it.");
   }

   // ---- wood ----

   private static void fetch(ServerPlayer p, Job j) {
      BlockPos tree = tree(j.level, j.at, j.tried);
      if (tree == null) {
         halt(p, j, "I'm out of wood and there are no wild trees near. I need about " + (need(j) + 3) / 4 + " more logs. Put some in the inventory and say continue.");
         return;
      }
      ArrayDeque<BlockPos> open = new ArrayDeque<>(List.of(tree));
      Set<BlockPos> seen = new HashSet<>(open);
      List<BlockPos> logs = new ArrayList<>();
      while (!open.isEmpty() && logs.size() < 180) {
         BlockPos b = open.poll();
         logs.add(b);
         for (BlockPos c : BlockPos.betweenClosed(b.offset(-1, -1, -1), b.offset(1, 1, 1))) {
            if (!seen.contains(c) && j.level.getBlockState(c).is(BlockTags.LOGS)) {
               seen.add(c.immutable());
               open.add(c.immutable());
            }
         }
      }
      j.tried.addAll(logs);
      logs.sort((a, b) -> b.getY() - a.getY());     // from the top down
      j.logs.addAll(logs);
      j.dry = 0;
   }

   /** The nearest log of a tree nobody planted by hand: it has wild leaves on it, and no house beside it. */
   private static BlockPos tree(ServerLevel l, BlockPos from, Set<BlockPos> not) {
      BlockPos.MutableBlockPos m = new BlockPos.MutableBlockPos();
      for (int r = 3; r <= 56; r++) {
         for (int i = -r; i <= r; i++) {
            for (int side = 0; side < 4; side++) {
               int x = from.getX() + (side < 2 ? i : side == 2 ? r : -r), z = from.getZ() + (side >= 2 ? i : side == 0 ? r : -r);
               if (!l.hasChunk(x >> 4, z >> 4)) {
                  continue;
               }
               m.set(x, l.getHeight(Heightmap.Types.MOTION_BLOCKING, x, z), z);
               boolean leaf = false;
               for (int k = 0; k < 14; k++) {
                  BlockState s = l.getBlockState(m.move(Direction.DOWN));
                  leaf |= wildLeaf(s);
                  if (s.is(BlockTags.LOGS)) {
                     if (leaf && !not.contains(m) && wild(l, m)) {
                        return m.immutable();
                     }
                     break;
                  }
                  if (!leaf && !s.isAir()) {
                     break;
                  }
               }
            }
         }
      }
      return null;
   }

   private static boolean wild(ServerLevel l, BlockPos b) {
      for (BlockPos c : BlockPos.betweenClosed(b.offset(-3, -7, -3), b.offset(3, 2, 3))) {
         BlockState s = l.getBlockState(c);
         if (s.is(BlockTags.PLANKS) || s.is(BlockTags.DOORS) || s.is(BlockTags.STAIRS) || s.is(BlockTags.SLABS) || s.is(BlockTags.FENCES) || s.is(BlockTags.BEDS) || s.hasBlockEntity() && !s.is(Blocks.BEE_NEST)) {
            return false;
         }
      }
      return true;
   }

   private static void fell(ServerPlayer p, Job j) {
      BlockPos b = j.logs.peek();
      j.look = b;
      if (j.stand == null || j.dry++ == 0) {
         Vec3 off = p.position().subtract(Vec3.atCenterOf(b)).multiply(1, 0, 1).normalize().scale(4);
         j.stand = BlockPos.containing(b.getX() + off.x, b.getY() + 3, b.getZ() + off.z);
      }
      if (!near(p, b, 11)) {
         if (j.dry > 600) {                         // can't get at this one
            j.logs.clear();
            j.dry = 0;
         }
         return;
      }
      if (j.clock % 3 != 0) {
         return;
      }
      j.logs.poll();
      BlockState s = j.level.getBlockState(b);
      if (s.is(BlockTags.LOGS) && !dig(p, j, b, s)) {
         j.logs.clear();
      }
      if (j.logs.isEmpty()) {
         j.dry = 0;
         if (j.purse + wealth(p) < Math.min(need(j) + j.purse, 220)) {
            fetchMore(p, j);
         }
      }
   }

   private static void fetchMore(ServerPlayer p, Job j) {
      if (tree(j.level, j.at, j.tried) != null) {
         fetch(p, j);
      }
   }

   // ---- remembering it ----

   private static void save(ServerPlayer p, Job j) {
      CompoundTag t = new CompoundTag();
      t.putString("level", j.level.dimension().location().toString());
      t.putLong("at", j.at.asLong());
      t.putString("turn", j.turn.name());
      t.putString("style", j.style);
      t.putString("size", j.size);
      t.putString("wood", j.wood);
      t.putBoolean("stone", j.stone);
      t.putInt("more", j.more);
      t.putInt("purse", j.purse);
      t.putBoolean("replace", j.replace);
      t.putBoolean("plan", j.plan != null);
      p.getPersistentData().put(KEY, t);
   }

   private static Job load(ServerPlayer p) {
      if (!p.getPersistentData().contains(KEY)) {
         return null;
      }
      CompoundTag t = p.getPersistentData().getCompound(KEY);
      Job j = new Job();
      for (ServerLevel l : p.server.getAllLevels()) {
         if (l.dimension().location().toString().equals(t.getString("level"))) {
            j.level = l;
         }
      }
      if (j.level == null) {
         return null;
      }
      j.at = BlockPos.of(t.getLong("at"));
      j.turn = Rotation.valueOf(t.getString("turn"));
      j.style = t.getString("style");
      j.size = t.getString("size");
      j.wood = t.getString("wood");
      j.stone = t.getBoolean("stone");
      j.more = t.getInt("more");
      j.purse = t.getInt("purse");
      j.replace = t.getBoolean("replace");
      if (t.getBoolean("plan")) {
         try {
            j.plan = Schematic.read(NbtIo.readCompressed(file(p), NbtAccounter.create(400_000_000L)));
         } catch (IOException e) {
            return null;
         }
         if (j.plan.wrong() != null) {
            return null;
         }
      }
      lay(j);
      return j;
   }
}
