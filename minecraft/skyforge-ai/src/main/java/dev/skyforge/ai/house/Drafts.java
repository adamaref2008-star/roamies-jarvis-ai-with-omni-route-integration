package dev.skyforge.ai.house;

import com.google.gson.JsonObject;
import com.mojang.blaze3d.platform.InputConstants;
import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.serialization.Dynamic;
import dev.skyforge.ai.forge.ForgeClient;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Base64;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.function.BiConsumer;
import java.util.stream.Stream;
import net.minecraft.SharedConstants;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.components.Button;
import dev.skyforge.ai.view.Sleek;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.renderer.LevelRenderer;
import net.minecraft.client.renderer.LightTexture;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.Sheets;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.NbtAccounter;
import net.minecraft.nbt.NbtIo;
import net.minecraft.nbt.NbtOps;
import net.minecraft.nbt.NbtUtils;
import net.minecraft.nbt.Tag;
import net.minecraft.network.chat.Component;
import net.minecraft.util.Mth;
import net.minecraft.util.datafix.DataFixers;
import net.minecraft.util.datafix.fixes.BlockStateData;
import net.minecraft.util.datafix.fixes.References;
import net.minecraft.world.item.Item;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.DoorBlock;
import net.minecraft.world.level.block.DoublePlantBlock;
import net.minecraft.world.level.block.RenderShape;
import net.minecraft.world.level.block.Rotation;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.DoubleBlockHalf;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.client.event.RenderLevelStageEvent;

/** Schematic files: reads every common kind, shows the building see-through where it will stand, and hands it to the builder. */
public final class Drafts extends Screen {
   private static final int ROWS = 11, LEFT = 128, CHUNK = 20000, SHOWN = 3500;
   private static Schematic plan;
   private static BlockPos at = BlockPos.ZERO;
   private static Rotation turn = Rotation.NONE;
   private static boolean replace, busy;
   private static String said = "Pick a file, or drop one here";
   private static List<BlockPos> skin = List.of();
   private static List<Map.Entry<Item, Integer>> list = List.of();
   private List<Path> files = List.of();
   private int first;

   public Drafts() {
      super(Component.literal("Schematics"));
   }

   // ---- finding files ----

   public static boolean isOne(Path f) {
      return f.toString().toLowerCase(Locale.ROOT).matches(".*\\.(schem|schematic|litematic|nbt)");
   }

   private static Path folder() {
      return Minecraft.getInstance().gameDirectory.toPath().resolve("schematics");
   }

   private static List<Path> found() {
      List<Path> out = new ArrayList<>();
      Path home = Path.of(System.getProperty("user.home"));
      for (Path dir : List.of(folder(), home.resolve("Downloads"), home.resolve("OneDrive").resolve("Downloads"))) {
         try (Stream<Path> s = Files.list(dir)) {
            s.filter(Drafts::isOne).filter(Files::isRegularFile).forEach(out::add);
         } catch (IOException e) {
            // no such folder here
         }
      }
      out.sort(Comparator.comparingLong((Path f) -> f.toFile().lastModified()).reversed());
      return out;
   }

   private static String plain(String s) {
      return s.toLowerCase(Locale.ROOT).replaceAll("\\.(schem|schematic|litematic|nbt)$", "").replaceAll("[^\\p{L}\\p{N}]", "");
   }

   /** From the assistant: a file or part of its name, and whether to look for a place alone or let the pilot line it up. */
   public static void asked(int id, JsonObject o, BiConsumer<Integer, String> answer) {
      String what = o.has("name") ? o.get("name").getAsString().strip() : "";
      boolean auto = o.has("place") && o.get("place").getAsString().equals("auto");
      List<Path> all = found();
      Path file = null;
      try {
         file = !what.isEmpty() && isOne(Path.of(what)) && Files.isRegularFile(Path.of(what)) ? Path.of(what) : null;
      } catch (RuntimeException e) {
         // a name, not a path
      }
      if (file == null && !plain(what).isEmpty()) {
         file = all.stream().filter(f -> plain(f.getFileName().toString()).equals(plain(what))).findFirst()
            .orElseGet(() -> all.stream().filter(f -> plain(f.getFileName().toString()).contains(plain(what))).findFirst().orElse(null));
      }
      if (file == null) {
         String have = String.join(", ", all.stream().limit(12).map(f -> f.getFileName().toString()).toList());
         answer.accept(id, (what.isEmpty() ? "Which schematic?" : "I can't find a schematic called " + what + ".") + (have.isEmpty()
            ? " There are none in Downloads or the game's schematics folder. They can drop a .schem, .schematic, .litematic or .nbt file on the app or the game." : " I can see: " + have + "."));
         return;
      }
      load(file, wrong -> {
         if (wrong != null) {
            answer.accept(id, wrong);
         } else if (auto) {
            send(id, false);
         } else {
            Minecraft.getInstance().setScreen(new Drafts());
            answer.accept(id, plan.name + " is laid out see-through in front of them, " + plan.w + " by " + plan.d + " and " + plan.h + " high, " + plan.blocks()
               + " blocks. They line it up with the buttons and press Build.");
         }
      });
   }

   // ---- reading them ----

   private static void load(Path file, java.util.function.Consumer<String> then) {
      if (busy) {
         then.accept("I'm still reading the last one.");
         return;
      }
      busy = true;
      said = "Reading " + file.getFileName() + "...";
      CompletableFuture.supplyAsync(() -> {
         try {
            if (Files.size(file) > 40_000_000) {
               return "That file is too big.";
            }
            Schematic s = parse(file);
            s.name = file.getFileName().toString().replaceAll("\\.[^.]+$", "");
            String wrong = s.wrong();
            if (wrong == null) {
               s.trim();
               return s;
            }
            return wrong;
         } catch (Exception | OutOfMemoryError e) {
            com.mojang.logging.LogUtils.getLogger().warn("[Skyforge] schematic {}", file, e);
            return "I can't read " + file.getFileName() + ". It may be damaged, or not a schematic.";
         }
      }, net.minecraft.Util.backgroundExecutor()).thenAcceptAsync(got -> {
         busy = false;
         if (got instanceof Schematic s) {
            plan = s;
            turn = Rotation.NONE;
            skin = skin(s);
            list = new ArrayList<>(s.needs().entrySet());
            put();
            said = s.unknown > 0 ? s.unknown + " blocks are from mods you don't have; they are left out" : "Drag to look round";
            then.accept(null);
         } else {
            said = (String)got;
            then.accept((String)got);
         }
      }, Minecraft.getInstance());
   }

   static Schematic parse(Path file) throws Exception {
      CompoundTag t;
      try {
         t = NbtIo.readCompressed(file, NbtAccounter.create(1L << 30));
      } catch (java.util.zip.ZipException e) {
         t = NbtIo.read(file);                       // a few programs don't compress
      }
      if (t == null) {
         throw new IOException("empty");
      }
      if (t.contains("Schematic", 10)) {
         t = t.getCompound("Schematic");
      }
      return t.contains("Regions", 10) ? litematic(t) : t.contains("palette") || t.contains("palettes") ? structure(t)
         : t.contains("Materials") || t.contains("Data", 7) && t.get("Blocks") != null && t.getTagType("Blocks") == 7 ? old(t) : sponge(t);
   }

   private static BlockState state(CompoundTag t, int version, Schematic s) {
      int now = SharedConstants.getCurrentVersion().getDataVersion().getVersion();
      Tag fixed = version > 0 && version < now ? DataFixers.getDataFixer().update(References.BLOCK_STATE, new Dynamic<>(NbtOps.INSTANCE, t), version, now).getValue() : t;
      CompoundTag c = (CompoundTag)fixed;
      BlockState b = NbtUtils.readBlockState(BuiltInRegistries.BLOCK.asLookup(), c);
      if (b.is(Blocks.AIR) && !c.getString("Name").matches("(minecraft:)?air")) {
         s.unknown = -Math.abs(s.unknown) - 1;        // counted by cell at the end
      }
      return b;
   }

   /** "minecraft:oak_stairs[facing=east,half=top]" in the form the game keeps. */
   private static CompoundTag spelled(String text) {
      CompoundTag t = new CompoundTag();
      int cut = text.indexOf('[');
      t.putString("Name", cut < 0 ? text : text.substring(0, cut));
      if (cut >= 0) {
         CompoundTag p = new CompoundTag();
         for (String one : text.substring(cut + 1, text.lastIndexOf(']')).split(",")) {
            String[] kv = one.split("=");
            if (kv.length == 2) {
               p.putString(kv[0].strip(), kv[1].strip());
            }
         }
         t.put("Properties", p);
      }
      return t;
   }

   private static void counted(Schematic s, List<String> names) {
      if (s.unknown < 0) {
         s.unknown = 0;
         for (int c : s.cells) {
            if (c >= 0 && c < s.palette.size() && s.palette.get(c).is(Blocks.AIR) && !names.get(c).matches("(minecraft:)?air")) {
               s.unknown++;
            }
         }
      }
   }

   private static void size(Schematic s, int w, int h, int d) throws IOException {
      if (w < 1 || h < 1 || d < 1 || (long)w * h * d > 40_000_000L) {
         throw new IOException("size " + w + " " + h + " " + d);
      }
      s.w = w;
      s.h = h;
      s.d = d;
      s.cells = new int[w * h * d];
   }

   private static void extra(Schematic s, int x, int y, int z, CompoundTag nbt) {
      if (x >= 0 && y >= 0 && z >= 0 && x < s.w && y < s.h && z < s.d && !nbt.isEmpty()) {
         CompoundTag t = nbt.copy();
         List.of("x", "y", "z", "Pos").forEach(t::remove);
         s.extra.put(s.index(x, y, z), t);
      }
   }

   private static Schematic sponge(CompoundTag t) throws IOException {
      Schematic s = new Schematic();
      size(s, t.getShort("Width") & 0xFFFF, t.getShort("Height") & 0xFFFF, t.getShort("Length") & 0xFFFF);
      CompoundTag in = t.contains("Blocks", 10) ? t.getCompound("Blocks") : t, names = in.getCompound("Palette");
      byte[] data = in.contains("Data", 7) ? in.getByteArray("Data") : in.getByteArray("BlockData");
      int most = 0;
      for (String k : names.getAllKeys()) {
         most = Math.max(most, names.getInt(k));
      }
      String[] text = new String[Math.min(most, 100000) + 1];
      for (String k : names.getAllKeys()) {
         text[names.getInt(k)] = k;
      }
      List<String> all = new ArrayList<>();
      for (String k : text) {
         CompoundTag c = spelled(k == null ? "minecraft:air" : k);
         all.add(c.getString("Name"));
         s.palette.add(state(c, t.getInt("DataVersion"), s));
      }
      for (int i = 0, n = 0; n < s.cells.length; n++) {
         int v = 0, shift = 0, b;
         do {
            b = data[i++];
            v |= (b & 127) << shift;
            shift += 7;
         } while ((b & 128) != 0);
         s.cells[n] = v;
      }
      for (Tag tag : in.getList(in.contains("BlockEntities") ? "BlockEntities" : "TileEntities", 10)) {
         CompoundTag e = (CompoundTag)tag, nbt = e.contains("Data", 10) ? e.getCompound("Data") : e.copy();
         int[] p = e.getIntArray("Pos");
         nbt.putString("id", e.getString("Id"));
         nbt.remove("Id");
         if (p.length == 3) {
            extra(s, p[0], p[1], p[2], nbt);
         }
      }
      counted(s, all);
      return s;
   }

   private static Schematic structure(CompoundTag t) throws IOException {
      Schematic s = new Schematic();
      ListTag size = t.getList("size", 3), names = t.contains("palette") ? t.getList("palette", 10) : t.getList("palettes", 9).getList(0);
      size(s, size.getInt(0), size.getInt(1), size.getInt(2));
      List<String> all = new ArrayList<>(List.of("minecraft:air"));
      s.palette.add(Blocks.AIR.defaultBlockState());
      for (Tag n : names) {
         all.add(((CompoundTag)n).getString("Name"));
         s.palette.add(state((CompoundTag)n, t.getInt("DataVersion"), s));
      }
      for (Tag n : t.getList("blocks", 10)) {
         CompoundTag b = (CompoundTag)n;
         ListTag p = b.getList("pos", 3);
         s.cells[s.index(p.getInt(0), p.getInt(1), p.getInt(2))] = b.getInt("state") + 1;
         extra(s, p.getInt(0), p.getInt(1), p.getInt(2), b.getCompound("nbt"));
      }
      counted(s, all);
      return s;
   }

   private static Schematic litematic(CompoundTag t) throws IOException {
      CompoundTag regions = t.getCompound("Regions");
      int version = t.getInt("MinecraftDataVersion");
      int[] low = {Integer.MAX_VALUE, Integer.MAX_VALUE, Integer.MAX_VALUE}, high = {Integer.MIN_VALUE, Integer.MIN_VALUE, Integer.MIN_VALUE};
      List<int[]> spots = new ArrayList<>();
      for (String k : regions.getAllKeys()) {
         CompoundTag r = regions.getCompound(k), p = r.getCompound("Position"), z = r.getCompound("Size");
         int[] one = new int[6];
         for (int i = 0; i < 3; i++) {
            String a = "xyz".substring(i, i + 1);
            int from = p.getInt(a), len = z.getInt(a);
            one[i] = len < 0 ? from + len + 1 : from;
            one[i + 3] = Math.abs(len);
            low[i] = Math.min(low[i], one[i]);
            high[i] = Math.max(high[i], one[i] + one[i + 3]);
         }
         spots.add(one);
      }
      Schematic s = new Schematic();
      size(s, high[0] - low[0], high[1] - low[1], high[2] - low[2]);
      List<String> all = new ArrayList<>(List.of("minecraft:air"));
      s.palette.add(Blocks.AIR.defaultBlockState());
      int n = 0;
      for (String k : regions.getAllKeys()) {
         CompoundTag r = regions.getCompound(k);
         int[] o = spots.get(n++);
         int base = s.palette.size(), dx = o[0] - low[0], dy = o[1] - low[1], dz = o[2] - low[2];
         ListTag names = r.getList("BlockStatePalette", 10);
         for (Tag b : names) {
            all.add(((CompoundTag)b).getString("Name"));
            s.palette.add(state((CompoundTag)b, version, s));
         }
         long[] data = r.getLongArray("BlockStates");
         int bits = Math.max(2, 32 - Integer.numberOfLeadingZeros(names.size() - 1));
         long mask = (1L << bits) - 1, i = 0;
         for (int y = 0; y < o[4]; y++) {
            for (int z = 0; z < o[5]; z++) {
               for (int x = 0; x < o[3]; x++, i++) {
                  long bit = i * bits;
                  int a = (int)(bit >> 6), off = (int)(bit & 63);
                  long v = data[a] >>> off;
                  if (off + bits > 64) {
                     v |= data[a + 1] << 64 - off;
                  }
                  int c = base + (int)(v & mask);
                  if (!s.palette.get(c).isAir() || s.cells[s.index(x + dx, y + dy, z + dz)] == 0) {
                     s.cells[s.index(x + dx, y + dy, z + dz)] = c;
                  }
               }
            }
         }
         for (Tag b : r.getList("TileEntities", 10)) {
            CompoundTag e = (CompoundTag)b;
            extra(s, e.getInt("x") + dx, e.getInt("y") + dy, e.getInt("z") + dz, e);
         }
      }
      counted(s, all);
      return s;
   }

   /** The numbered blocks of before 1.13. */
   private static Schematic old(CompoundTag t) throws IOException {
      Schematic s = new Schematic();
      size(s, t.getShort("Width") & 0xFFFF, t.getShort("Height") & 0xFFFF, t.getShort("Length") & 0xFFFF);
      byte[] ids = t.getByteArray("Blocks"), data = t.getByteArray("Data"), add = t.getByteArray("AddBlocks");
      Map<Integer, Integer> known = new java.util.HashMap<>();
      List<String> all = new ArrayList<>();
      for (int i = 0; i < s.cells.length; i++) {
         int id = ids[i] & 255;
         if (add.length > i >> 1) {
            id |= (i % 2 == 0 ? add[i >> 1] & 15 : (add[i >> 1] & 240) >> 4) << 8;
         }
         int key = id << 4 | data[i] & 15;
         Integer c = known.get(key);
         if (c == null) {
            CompoundTag b = id > 255 ? spelled("unknown:block") : BlockStateData.getTag(key).convert(NbtOps.INSTANCE).getValue() instanceof CompoundTag k ? k : new CompoundTag();
            c = s.palette.size();
            s.palette.add(state(b, 1451, s));
            all.add(b.getString("Name"));
            known.put(key, c);
         }
         s.cells[i] = c;
      }
      counted(s, all);
      s.old = true;
      doors(s);
      return s;
   }

   /** Each half of an old door knows only half of how it stands. */
   private static void doors(Schematic s) {
      for (int i = 0; i + s.w * s.d < s.cells.length; i++) {
         int j = i + s.w * s.d;
         BlockState low = s.palette.get(s.cells[i]), up = s.palette.get(s.cells[j]);
         if (low.getBlock() instanceof DoorBlock && up.is(low.getBlock()) && low.getValue(DoorBlock.HALF) == DoubleBlockHalf.LOWER && up.getValue(DoorBlock.HALF) == DoubleBlockHalf.UPPER) {
            BlockState whole = low.setValue(DoorBlock.HINGE, up.getValue(DoorBlock.HINGE)).setValue(DoorBlock.POWERED, up.getValue(DoorBlock.POWERED));
            s.cells[i] = listed(s, whole);
            s.cells[j] = listed(s, whole.setValue(DoorBlock.HALF, DoubleBlockHalf.UPPER));
         } else if (low.getBlock() instanceof DoublePlantBlock && up.getBlock() instanceof DoublePlantBlock && low.getValue(DoublePlantBlock.HALF) == DoubleBlockHalf.LOWER) {
            s.cells[j] = listed(s, low.setValue(DoublePlantBlock.HALF, DoubleBlockHalf.UPPER));
         }
      }
   }

   private static int listed(Schematic s, BlockState b) {
      int i = s.palette.indexOf(b);
      if (i < 0) {
         i = s.palette.size();
         s.palette.add(b);
      }
      return i;
   }

   // ---- lining it up ----

   private static BlockPos real(BlockPos p) {
      return at.offset(new BlockPos(p.getX() - plan.w / 2, p.getY(), p.getZ() - plan.d / 2).rotate(turn));
   }

   /** On the ground in front of the pilot, its first side towards them. */
   private static void put() {
      var p = Minecraft.getInstance().player;
      if (p == null || plan == null) {
         return;
      }
      Direction ahead = p.getDirection();
      turn = switch (ahead) {
         case WEST -> Rotation.CLOCKWISE_90;
         case NORTH -> Rotation.CLOCKWISE_180;
         case EAST -> Rotation.COUNTERCLOCKWISE_90;
         default -> Rotation.NONE;
      };
      BlockPos b = p.blockPosition().relative(ahead, plan.d / 2 + (int)Math.max(5, Math.max(plan.w, plan.h) * 0.8));
      at = new BlockPos(b.getX(), p.level().getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, b.getX(), b.getZ()) - 1, b.getZ());
      if (Math.abs(at.getY() - p.getY()) > 24) {
         at = at.atY(p.getBlockY() - 1);
      }
   }

   private static List<BlockPos> skin(Schematic s) {
      List<BlockPos> out = new ArrayList<>();
      for (int y = 0; y < s.h; y++) {
         for (int z = 0; z < s.d; z++) {
            for (int x = 0; x < s.w; x++) {
               if (!Schematic.empty(s.at(x, y, z))) {
                  for (Direction k : Direction.values()) {
                     if (!s.at(x + k.getStepX(), y + k.getStepY(), z + k.getStepZ()).canOcclude()) {
                        out.add(new BlockPos(x, y, z));
                        break;
                     }
                  }
               }
            }
         }
      }
      if (out.size() > SHOWN) {                      // a big one is shown as an even sample
         List<BlockPos> some = new ArrayList<>();
         for (int i = 0; i < SHOWN; i++) {
            some.add(out.get((int)((long)i * out.size() / SHOWN)));
         }
         return some;
      }
      return out;
   }

   private static void send(int id, boolean here) {
      try {
         ByteArrayOutputStream out = new ByteArrayOutputStream();
         NbtIo.writeCompressed(plan.write(), out);
         String all = Base64.getEncoder().encodeToString(out.toByteArray());
         int parts = (all.length() + CHUNK - 1) / CHUNK;
         for (int i = 0; i < parts; i++) {
            JsonObject o = new JsonObject();
            o.addProperty("op", "schematic");
            o.addProperty("part", i);
            o.addProperty("parts", parts);
            o.addProperty("data", all.substring(i * CHUNK, Math.min(all.length(), (i + 1) * CHUNK)));
            if (i == parts - 1) {
               o.addProperty("here", here);
               o.addProperty("replace", here && replace);
               o.addProperty("x", at.getX());
               o.addProperty("y", at.getY());
               o.addProperty("z", at.getZ());
               o.addProperty("turn", turn.ordinal());
            }
            ForgeClient.ask(i == parts - 1 ? id : -1, o);
         }
      } catch (IOException e) {
         said = "That could not be sent.";
      }
   }

   // ---- the screen ----

   @Override
   protected void init() {
      try {
         Files.createDirectories(folder());
      } catch (IOException e) {
         // then only Downloads is searched
      }
      files = found();
      fill();
      if (!minecraft.options.hideGui) {              // no hand or hotbar over the preview
         minecraft.options.hideGui = hid = true;
      }
   }

   @Override
   public void removed() {
      if (hid) {
         minecraft.options.hideGui = hid = false;
      }
   }

   private boolean hid;

   private void fill() {
      clearWidgets();
      for (int i = 0; i < ROWS && first + i < files.size(); i++) {
         Path f = files.get(first + i);
         addRenderableWidget(Sleek.of(font.plainSubstrByWidth(f.getFileName().toString(), LEFT - 24), 6, 22 + i * 15, LEFT - 13, 14, b -> load(f, w -> fill())).on(() -> plan != null && plan.name.equals(f.getFileName().toString().replaceAll("\\.[^.]+$", ""))).left());
      }
      if (plan == null) {
         return;
      }
      int y = height - 20, x = LEFT + 6;
      for (Object[] k : new Object[][]{{"Turn", 30, (Runnable)() -> turn = turn.getRotated(Rotation.CLOCKWISE_90)}, {"<", 16, (Runnable)() -> move(1, 0)}, {">", 16, (Runnable)() -> move(-1, 0)},
         {"Away", 30, (Runnable)() -> move(0, 1)}, {"Near", 30, (Runnable)() -> move(0, -1)}, {"Up", 22, (Runnable)() -> at = at.above()}, {"Down", 30, (Runnable)() -> at = at.below()}}) {
         addRenderableWidget(Sleek.of((String)k[0], x, y, (int)k[1], 16, b -> ((Runnable)k[2]).run()));
         x += (int)k[1] + 2;
      }
      addRenderableWidget(Sleek.of("Build here", width - 78, y, 72, 16, b -> build(true)).strong());
      addRenderableWidget(Sleek.of("Find a spot", width - 78, y - 18, 72, 16, b -> build(false)));
      addRenderableWidget(Sleek.of(replace ? "Replace: on" : "Replace: off", width - 78, y - 36, 72, 16, b -> {
         replace = !replace;
         said = replace ? "Blocks in the way are taken out, but never chests or machines" : "It stops if something you built is in the way";
         fill();
      }));
   }

   private void move(int side, int ahead) {
      int far = hasShiftDown() ? 5 : 1;
      Direction d = minecraft.player.getDirection();
      at = at.relative(d, ahead * far).relative(d.getCounterClockWise(), side * far);
   }

   private void build(boolean here) {
      minecraft.setScreen(null);
      send(0, here);
   }

   @Override
   public void onFilesDrop(List<Path> dropped) {
      dropped.stream().filter(Drafts::isOne).findFirst().ifPresentOrElse(this::take, () -> said = "That isn't a schematic");
   }

   /** A dropped file is kept with the others and laid out at once. */
   public void take(Path f) {
      try {
         Path kept = folder().resolve(f.getFileName().toString());
         if (!Files.exists(kept)) {
            Files.createDirectories(folder());
            Files.copy(f, kept);
         }
      } catch (IOException e) {
         // it can still be read from where it is
      }
      files = found();
      load(f, w -> fill());
   }

   @Override
   public boolean mouseDragged(double mx, double my, int button, double dx, double dy) {
      if (super.mouseDragged(mx, my, button, dx, dy)) {
         return true;
      }
      minecraft.player.turn(-dx * 4, -dy * 4);
      return true;
   }

   @Override
   public boolean mouseScrolled(double mx, double my, double sx, double sy) {
      first = Mth.clamp(first - (int)Math.signum(sy), 0, Math.max(0, files.size() - ROWS));
      fill();
      return true;
   }

   @Override
   public boolean keyPressed(int key, int scan, int mods) {
      if (plan != null) {
         switch (key) {
            case InputConstants.KEY_LEFT -> move(1, 0);
            case InputConstants.KEY_RIGHT -> move(-1, 0);
            case InputConstants.KEY_UP -> move(0, 1);
            case InputConstants.KEY_DOWN -> move(0, -1);
            case InputConstants.KEY_PAGEUP -> at = at.above();
            case InputConstants.KEY_PAGEDOWN -> at = at.below();
            case InputConstants.KEY_R -> turn = turn.getRotated(Rotation.CLOCKWISE_90);
            default -> {
               return super.keyPressed(key, scan, mods);
            }
         }
         return true;
      }
      return super.keyPressed(key, scan, mods);
   }

   @Override
   public boolean isPauseScreen() {
      return false;
   }

   @Override
   public void renderBackground(GuiGraphics g, int mx, int my, float partial) {
      Sleek.tint = 0xFF63D8FF;
      Sleek.panel(g, 2, 2, LEFT - 2, height - 4, Sleek.tint);
      Sleek.scroll(g, LEFT - 5, 22, ROWS * 15 - 1, first, ROWS, files.size());
      if (plan != null) {
         Sleek.panel(g, LEFT + 4, height - 26, 196, 24, Sleek.tint);
         Sleek.panel(g, width - 82, height - 62, 80, 60, Sleek.tint);
      }
      if (plan != null) {
         Sleek.panel(g, width - 106, 2, 104, 20 + Math.min(10, list.size()) * 10, Sleek.tint);
      }
   }

   @Override
   public void render(GuiGraphics g, int mx, int my, float partial) {
      super.render(g, mx, my, partial);
      g.drawString(font, "SCHEMATICS", 8, 8, 0xFF63D8FF);
      if (files.isEmpty()) {
         g.drawWordWrap(font, Component.literal("Nothing here yet. Drop a .schem, .schematic, .litematic or .nbt file on this window, or save it in Downloads."), 8, 26, LEFT - 16, 0xFFB8D8E8);
      }
      g.drawWordWrap(font, Component.literal(said), 8, height - 40, LEFT - 14, 0xFFFFB45A);
      if (plan == null) {
         return;
      }
      String about = plan.w + " x " + plan.d + ", " + plan.h + " high, " + plan.blocks() + " blocks";
      Sleek.panel(g, LEFT + 4, 2, 14 + Math.max(font.width(about), font.width(font.plainSubstrByWidth(plan.name, 160))), 29, Sleek.tint);
      g.drawString(font, font.plainSubstrByWidth(plan.name, 160), LEFT + 11, 8, 0xFFFFFFFF);
      g.drawString(font, about, LEFT + 11, 19, 0xFFB8D8E8);
      g.drawString(font, "NEEDS", width - 98, 8, 0xFF63D8FF);
      for (int i = 0; i < Math.min(10, list.size()); i++) {
         Item it = list.get(i).getKey();
         int need = list.get(i).getValue(), have = minecraft.player.isCreative() ? need : minecraft.player.getInventory().countItem(it);
         String text = need + " " + it.getDescription().getString();
         g.drawString(font, font.plainSubstrByWidth(text, 92), width - 98, 19 + i * 10, have >= need ? 0xFF55F07A : 0xFFFFB45A);
      }
   }

   // ---- the see-through building ----

   public static void draw(RenderLevelStageEvent e) {
      Minecraft mc = Minecraft.getInstance();
      if (e.getStage() != RenderLevelStageEvent.Stage.AFTER_TRANSLUCENT_BLOCKS || plan == null || !(mc.screen instanceof Drafts)) {
         return;
      }
      PoseStack pose = e.getPoseStack();
      Vec3 eye = e.getCamera().getPosition();
      MultiBufferSource.BufferSource out = mc.renderBuffers().bufferSource();
      MultiBufferSource faint = type -> new Faint(out.getBuffer(Sheets.translucentCullBlockSheet()));
      for (BlockPos k : skin) {
         BlockState s = plan.at(k.getX(), k.getY(), k.getZ()).rotate(turn);
         if (s.getRenderShape() != RenderShape.MODEL) {
            continue;
         }
         BlockPos b = real(k);
         pose.pushPose();
         pose.translate(b.getX() - eye.x + 0.001, b.getY() - eye.y + 0.001, b.getZ() - eye.z + 0.001);
         mc.getBlockRenderer().renderSingleBlock(s, pose, faint, LightTexture.FULL_BRIGHT, OverlayTexture.NO_OVERLAY);
         pose.popPose();
      }
      out.endBatch(Sheets.translucentCullBlockSheet());
      AABB box = AABB.encapsulatingFullBlocks(real(BlockPos.ZERO), real(new BlockPos(plan.w - 1, plan.h - 1, plan.d - 1))).move(eye.scale(-1));
      LevelRenderer.renderLineBox(pose, out.getBuffer(RenderType.lines()), box, 0.39F, 0.85F, 1, 1);
      out.endBatch(RenderType.lines());
   }

   private record Faint(VertexConsumer to) implements VertexConsumer {
      @Override
      public VertexConsumer addVertex(float x, float y, float z) {
         to.addVertex(x, y, z);
         return this;
      }

      @Override
      public VertexConsumer setColor(int r, int g, int b, int a) {
         to.setColor((int)(r * 0.85F), (int)(g * 0.95F), Math.min(255, b + 20), a * 165 / 255);
         return this;
      }

      @Override
      public VertexConsumer setUv(float u, float v) {
         to.setUv(u, v);
         return this;
      }

      @Override
      public VertexConsumer setUv1(int u, int v) {
         to.setUv1(u, v);
         return this;
      }

      @Override
      public VertexConsumer setUv2(int u, int v) {
         to.setUv2(u, v);
         return this;
      }

      @Override
      public VertexConsumer setNormal(float x, float y, float z) {
         to.setNormal(x, y, z);
         return this;
      }
   }
}
