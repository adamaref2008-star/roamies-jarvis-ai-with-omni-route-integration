package dev.skyforge.ai.forge;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.mojang.logging.LogUtils;
import com.mojang.serialization.Codec;
import dev.skyforge.deploy.StoredSuit;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.power.SuitData;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitArmorItem;
import dev.skyforge.suit.SuitHelper;
import dev.skyforge.workshop.Blueprints;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.function.Consumer;
import java.util.function.Supplier;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.HolderLookup;
import net.minecraft.core.component.DataComponentType;
import net.minecraft.core.component.DataComponents;
import net.minecraft.core.registries.Registries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.EquipmentSlotGroup;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.ai.attributes.AttributeModifier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.SoundType;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.entity.BlockEntityType;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.minecraft.world.level.saveddata.SavedData;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.ModContainer;
import net.neoforged.fml.common.Mod;
import net.neoforged.fml.config.ModConfig;
import net.neoforged.neoforge.common.ModConfigSpec;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.BuildCreativeModeTabContentsEvent;
import net.neoforged.neoforge.event.ItemAttributeModifierEvent;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;
import net.neoforged.neoforge.event.server.ServerStartedEvent;
import net.neoforged.neoforge.event.server.ServerStoppedEvent;
import net.neoforged.neoforge.network.PacketDistributor;
import net.neoforged.neoforge.network.event.RegisterPayloadHandlersEvent;
import net.neoforged.neoforge.registries.DeferredBlock;
import net.neoforged.neoforge.registries.DeferredItem;
import net.neoforged.neoforge.registries.DeferredRegister;

/** Suits, cores and mechanics made while the game runs. The server owns the list; it is saved with the world. */
@Mod("skyforge")
public final class Forge {
   private static final String ID = "skyforge";
   /** The one core that is always there. It can't be changed or thrown away. */
   public static final String NANO = "nano";
   private static final int STOCK = Suit.values().length - Slots.COUNT, MOST = 48;
   private static final Blueprint[] SUITS = new Blueprint[Slots.COUNT];
   /** The suits that come with the mod sit in the last slots, unless this world already keeps a design of its own there. */
   private static final List<JsonObject> BUILT_IN = builtIn();
   private static final int FIRST = Slots.COUNT - BUILT_IN.size();
   private static final Map<String, CoreSpec> CORES = new ConcurrentSkipListMap<>();
   private static final Map<String, Power> MECHANICS = new ConcurrentSkipListMap<>();
   private static final DeferredRegister.Items ITEMS = DeferredRegister.createItems(ID);
   private static final DeferredRegister<DataComponentType<?>> PARTS = DeferredRegister.create(Registries.DATA_COMPONENT_TYPE, ID);
   public static final Supplier<DataComponentType<String>> CORE_ID = PARTS.register("forged_core",
      () -> DataComponentType.<String>builder().persistent(Codec.STRING).networkSynchronized(ByteBufCodecs.STRING_UTF8).build());
   public static final Supplier<DataComponentType<List<String>>> FITTED = PARTS.register("fitted_mechanics",
      () -> DataComponentType.<List<String>>builder().persistent(Codec.STRING.listOf()).networkSynchronized(ByteBufCodecs.STRING_UTF8.apply(ByteBufCodecs.list())).build());
   private static final Supplier<DataComponentType<Integer>> EDIT = PARTS.register("forged_edit",
      () -> DataComponentType.<Integer>builder().persistent(Codec.INT).networkSynchronized(ByteBufCodecs.VAR_INT).build());
   public static final List<DeferredItem<Item>> CORE_ITEMS = new ArrayList<>();
   public static final DeferredItem<Item> NANO_CORE = ITEMS.register("nano_core", () -> new ForgedCoreItem(3, new Item.Properties().stacksTo(16).fireResistant().component(CORE_ID.get(), NANO)));
   private static final DeferredRegister.Blocks BLOCKS = DeferredRegister.createBlocks(ID);
   private static final DeferredRegister<BlockEntityType<?>> MACHINES = DeferredRegister.create(Registries.BLOCK_ENTITY_TYPE, ID);
   public static final DeferredBlock<PrinterBlock> PRINTER = BLOCKS.register("suit_printer", () -> new PrinterBlock(
      BlockBehaviour.Properties.of().strength(3.5F).requiresCorrectToolForDrops().sound(SoundType.METAL).noOcclusion().lightLevel(s -> 9)));
   public static final DeferredItem<BlockItem> PRINTER_ITEM = ITEMS.registerSimpleBlockItem(PRINTER);
   public static final Supplier<BlockEntityType<PrinterBlock.Machine>> PRINTER_ENTITY = MACHINES.register("suit_printer",
      () -> BlockEntityType.Builder.of(PrinterBlock.Machine::new, PRINTER.get()).build(null));
   private static final ModConfigSpec SPEC;
   private static final ModConfigSpec.BooleanValue MATERIALS, ANYONE;
   /** Set by the game's own side: what to do with a message from the server. */
   public static Consumer<JsonObject> client = o -> { };

   static {
      for (int t = 1; t <= 4; t++) {
         int tier = t;
         CORE_ITEMS.add(ITEMS.register("forged_core_" + t, () -> new ForgedCoreItem(tier, new Item.Properties().stacksTo(16).fireResistant())));
      }
      ModConfigSpec.Builder b = new ModConfigSpec.Builder();
      MATERIALS = b.comment("In survival, building a designed suit uses up the same parts as the stock suit its body comes from.").define("suitsCostMaterials", false);
      ANYONE = b.comment("On a server, let every player design suits. Off: operators only.").define("anyoneMayDesign", false);
      SPEC = b.build();
   }

   public Forge(IEventBus bus, ModContainer container) {
      ITEMS.register(bus);
      PARTS.register(bus);
      BLOCKS.register(bus);
      MACHINES.register(bus);
      dev.skyforge.ai.gear.Gear.register(bus);
      dev.skyforge.ai.care.Care.register(bus, container);
      container.registerConfig(ModConfig.Type.COMMON, SPEC, "skyforge-forge.toml");
      bus.addListener((RegisterPayloadHandlersEvent e) -> e.registrar("1").playBidirectional(Note.TYPE, Note.CODEC, (note, ctx) -> {
         JsonObject o = parse(note.json());
         if (o == null) {
            return;
         }
         if (ctx.player() instanceof ServerPlayer p) {
            asked(p, o);
         } else {
            heard(o);
         }
      }));
      bus.addListener((BuildCreativeModeTabContentsEvent e) -> {
         if (e.getTab() == ModContent.TAB.get()) {
            // the stock tab leaves out everything but the nano reactors, so the rest is put back here
            var there = e.getParentEntries();
            ModContent.ITEMS.getEntries().forEach(i -> {
               ItemStack s = new ItemStack(i.get());
               boolean blank = i.get() instanceof dev.skyforge.suit.SuitArmorItem a && slot(a.suit) >= 0;
               if (!blank && i.get() != ModContent.NOVA_SEED.get() && !there.contains(s)) {
                  // a suit can't fly without a core, so a chest piece taken from here has one in it
                  if (i.get() instanceof dev.skyforge.suit.SuitArmorItem c && c.getEquipmentSlot() == EquipmentSlot.CHEST && c.suit != Suit.RIG) {
                     s.set(ModContent.CORE.get(), c.suit.coreTier());
                  }
                  e.accept(s);
               }
            });
            e.remove(new ItemStack(ModContent.NOVA_SEED.get()), net.minecraft.world.item.CreativeModeTab.TabVisibility.PARENT_AND_SEARCH_TABS);
            e.accept(PRINTER_ITEM.get());
            e.accept(dev.skyforge.ai.care.Care.BAY_ITEM.get());
            e.accept(NANO_CORE.get());
            READY.forEach((id, c) -> e.accept(living(c) >= 0 ? holding(id, c, living(c)) : coreItem(id, c.tier)));
            dev.skyforge.ai.gear.Gear.items().forEach(e::accept);
         }
         for (Suit s : Suit.values()) {
            if (slot(s) >= 0) {
               ModContent.ARMOR.get(s).values().forEach(i -> e.remove(new ItemStack(i.get()), net.minecraft.world.item.CreativeModeTab.TabVisibility.PARENT_AND_SEARCH_TABS));
               if (slot(s) >= FIRST && e.getTab() == ModContent.TAB.get()) {
                  Map<EquipmentSlot, ItemStack> set = pieces(s);
                  for (EquipmentSlot k : SuitHelper.ARMOR) {
                     e.accept(set.get(k));
                  }
                  if (s.nano() && READY.values().stream().noneMatch(c -> living(c) == slot(s))) {                  // and all four folded into a reactor
                     ItemStack seed = new ItemStack(ModContent.NOVA_SEED.get());
                     seed.set(net.minecraft.core.component.DataComponents.CONTAINER, net.minecraft.world.item.component.ItemContainerContents.fromItems(java.util.stream.Stream.of(SuitHelper.ARMOR).map(set::get).toList()));
                     if (!e.getParentEntries().contains(seed)) {      // the stock tab may have folded the same one already
                        e.accept(seed);
                     }
                  }
               }
            }
         }
      });
      NeoForge.EVENT_BUS.addListener((ServerStartedEvent e) -> Save.load(e.getServer()));
      NeoForge.EVENT_BUS.addListener((ServerStoppedEvent e) -> clear());
      dev.skyforge.ai.house.Builder.listen();
      NeoForge.EVENT_BUS.addListener((PlayerEvent.PlayerLoggedInEvent e) -> {
         if (e.getEntity() instanceof ServerPlayer p) {
            PacketDistributor.sendToPlayer(p, Note.of(everything()));
         }
      });
      NeoForge.EVENT_BUS.addListener(Forge::armour);
      Powers.listen();
      dev.skyforge.ai.space.Voyage.listen();
      clear();
   }

   // ---- what there is ----

   public static int slot(Suit suit) {
      return suit == null ? -1 : Math.max(-1, suit.ordinal() - STOCK);
   }

   public static Blueprint of(Suit suit) {
      int i = slot(suit);
      return i < 0 ? null : SUITS[i];
   }

   public static Suit suit(int slot) {
      return Suit.values()[STOCK + slot];
   }

   /** The stock suit a design takes its body from; a stock suit is its own. */
   public static Suit base(Suit suit) {
      if (slot(suit) < 0) {
         return suit;
      }
      Blueprint b = of(suit);
      return b == null ? Suit.VANGUARD : b.base;
   }

   public static List<Suit> made() {
      List<Suit> out = new ArrayList<>();
      for (int i = 0; i < SUITS.length; i++) {
         if (SUITS[i] != null) {
            out.add(suit(i));
         }
      }
      return out;
   }

   public static Map<String, CoreSpec> cores() {
      return CORES;
   }

   public static Map<String, Power> mechanics() {
      return MECHANICS;
   }

   public static CoreSpec core(ItemStack stack) {
      String id = stack.get(CORE_ID.get());
      return id == null ? null : CORES.get(id);
   }

   /** A core of their own making, as against Skyforge's. */
   public static boolean changeable(String name) {
      return CORES.entrySet().stream().anyMatch(e -> e.getValue().name.equals(name) && !e.getKey().equals(NANO) && !e.getKey().startsWith("ready_"));
   }

   /** The core as it is seen: the one that was forged, or else the look the suit gives a plain one. */
   public static CoreSpec coreSeen(LivingEntity e) {
      CoreSpec c = coreIn(e);
      if (c != null) {
         return c;
      }
      Blueprint b = Forge.of(SuitHelper.worn(e, net.minecraft.world.entity.EquipmentSlot.CHEST));
      return b == null ? null : b.reactor;
   }

   public static CoreSpec coreIn(LivingEntity e) {
      return core(SuitHelper.socket(e));
   }

   /** What was fitted to the worn suit, in the order of its keys. Suits and cores bring no powers of their own. */
   public static List<Power> powers(LivingEntity e) {
      Suit suit = SuitHelper.active(e);
      if (suit == null || !SuitHelper.powered(e)) {
         return List.of();
      }
      List<Power> out = new ArrayList<>();
      ItemStack socket = SuitHelper.socket(e);
      dev.skyforge.ai.gear.Gear.in(socket).stream().filter(m -> m.power() != null).forEach(m -> out.add(m.power()));
      for (String id : socket.getOrDefault(FITTED.get(), List.<String>of())) {
         Power p = MECHANICS.get(id);
         if (p != null) {
            out.add(p);
         }
      }
      return out.size() > dev.skyforge.ai.gear.Gear.SLOTS ? out.subList(0, dev.skyforge.ai.gear.Gear.SLOTS) : out;
   }

   public static List<Power> keyed(LivingEntity e) {
      return powers(e).stream().filter(p -> p.trigger().equals("key")).toList();
   }

   private static JsonObject everything() {
      JsonObject o = new JsonObject();
      o.addProperty("t", "all");
      JsonObject suits = new JsonObject(), cores = new JsonObject(), mechanics = new JsonObject();
      for (int i = 0; i < SUITS.length; i++) {
         if (SUITS[i] != null) {
            suits.add(String.valueOf(i), SUITS[i].write());
         }
      }
      CORES.forEach((k, v) -> cores.add(k, v.write()));
      MECHANICS.forEach((k, v) -> mechanics.add(k, v.write()));
      o.add("suits", suits);
      o.add("cores", cores);
      o.add("mechanics", mechanics);
      return o;
   }

   private static void fill(JsonObject o) {
      JsonObject suits = o.has("suits") ? o.getAsJsonObject("suits") : new JsonObject();
      for (int i = 0; i < SUITS.length; i++) {
         String k = String.valueOf(i);
         put(i, suits.has(k) ? new Blueprint(suits.getAsJsonObject(k)) : null);
      }
      CORES.clear();
      MECHANICS.clear();
      if (o.has("cores")) {
         o.getAsJsonObject("cores").entrySet().forEach(e -> CORES.put(e.getKey(), new CoreSpec(e.getValue().getAsJsonObject())));
      }
      CORES.put(NANO, nanoCore());
      CORES.putAll(READY);
      if (o.has("mechanics")) {
         o.getAsJsonObject("mechanics").entrySet().forEach(e -> {
            Power p = Power.read(e.getValue().getAsJsonObject());
            if (p != null) {
               MECHANICS.put(e.getKey(), p);
            }
         });
      }
   }

   private static List<JsonObject> builtIn() {
      List<JsonObject> out = new ArrayList<>();
      try (var in = Forge.class.getResourceAsStream("/skyforge_suits/builtin.json")) {
         JsonParser.parseReader(new java.io.InputStreamReader(in, java.nio.charset.StandardCharsets.UTF_8)).getAsJsonArray().forEach(e -> out.add(e.getAsJsonObject()));
      } catch (java.io.IOException | RuntimeException e) {
         LogUtils.getLogger().error("[Skyforge] the built-in suits could not be read", e);
      }
      return out;
   }

   /** Still exactly as it came with the mod. */
   private static boolean untouched(int slot) {
      return slot >= FIRST && SUITS[slot] != null && SUITS[slot].write().equals(new Blueprint(BUILT_IN.get(slot - FIRST)).write());
   }

   /** Cores everybody has: one of each shape, each with its own light. */
   private static final Map<String, CoreSpec> READY = ready();

   private static Map<String, CoreSpec> ready() {
      Map<String, CoreSpec> out = new java.util.LinkedHashMap<>();
      String[][] all = {{"Halo", "circle", "coils", "#6FE3FF", "Ten coils that hand one spark round and round.", "1.6", "2", "1.5"}, {"Delta", "triangle", "rings", "#8CF0FF", "Three sides, and everything falls inwards.", "1.3", "3.2", "1"},
         {"Hive", "hexagon", "web", "#FFB23E", "Six walls strung with live wire.", "2.4", "1.4", "2"}, {"Shard", "diamond", "stone", "#B57BFF", "A single cut stone that never dims.", "2", "1.8", "1"},
         {"Pulsar", "star", "spokes", "#FF5A6E", "It throws a spark to every point.", "1.2", "2.6", "3"}, {"Vault", "square", "vortex", "#5CFFB0", "Four thick walls round a slow whirlpool.", "3.2", "0.9", "2"},
         {"Maelstrom", "circle", "vortex", "#4E8CFF", "A storm with a rim round it.", "1.8", "2.2", "1"}, {"Trident", "triangle", "spokes", "#FFD24A", "Three beams meet in the middle.", "1.4", "2.4", "2"},
         {"Legion", "circle", "orbits", "#FFC25A", "Strong enough for a whole house of suits. They come when it calls.", "4", "5", "4"}, {"Aurelian", "circle", "coils", "#7FDCFF", "A ring of coils with a red and gold suit asleep inside.", "3", "3.5", "3"}};
      for (String[] c : all) {
         JsonObject o = new JsonObject();
         String[] key = {"name", "shape", "design", "colour", "story", "capacity", "recharge", "cooling"};
         for (int i = 0; i < key.length; i++) {
            o.addProperty(key[i], i == 0 ? c[0] + (c[0].equals("Aurelian") ? " Reactor" : " Core") : c[i]);
         }
         o.addProperty("tier", c[0].equals("Legion") || c[0].equals("Aurelian") ? 4 : 3);
         if (c[0].equals("Aurelian")) {
            o.addProperty("suit", "Aurelian");
         }
         out.put("ready_" + c[0].toLowerCase(java.util.Locale.ROOT), new CoreSpec(o));
      }
      return out;
   }

   private static CoreSpec nanoCore() {
      return new CoreSpec(parse("""
         {"name": "Nano Core", "story": "Grown from nanoweave round a caught spark. The cage never stops rebuilding itself.", "tier": 3, "colour": "#2F74FF",
          "capacity": 1.6, "recharge": 2.2, "cooling": 1.5}
         """));
   }

   private static void put(int slot, Blueprint given) {
      Blueprint b = given == null && slot >= FIRST ? new Blueprint(BUILT_IN.get(slot - FIRST)) : given;
      SUITS[slot] = b;
      if (b == null) {
         Blueprint.blank(suit(slot), slot);
      } else {
         b.apply(suit(slot));
      }
   }

   public static void clear() {
      fill(new JsonObject());
   }

   private static void heard(JsonObject o) {
      // in single player the server is this same program and has already filled everything in
      if (word(o, "t").equals("all") && net.neoforged.neoforge.server.ServerLifecycleHooks.getCurrentServer() == null) {
         fill(o);
      }
      client.accept(o);
   }

   private static JsonObject parse(String json) {
      try {
         return JsonParser.parseString(json).getAsJsonObject();
      } catch (RuntimeException e) {
         return null;
      }
   }

   private static String word(JsonObject o, String key) {
      return o.has(key) && o.get(key).isJsonPrimitive() ? o.get(key).getAsString().strip() : "";
   }

   // ---- what is asked for ----

   private static void asked(ServerPlayer p, JsonObject o) {
      String said;
      try {
         said = word(o, "op").equals("power") ? Powers.press(p, word(o, "name"))
            : word(o, "op").equals("shape") ? dev.skyforge.ai.gear.Stance.next(p)
            : word(o, "op").equals("style") ? dev.skyforge.ai.gear.FlightStyle.pick(p, word(o, "name"))
            : word(o, "op").equals("party") ? dev.skyforge.ai.heart.Party.asked(p, word(o, "name"))
            : word(o, "op").equals("remote") ? dev.skyforge.ai.heart.Hearts.asked(p, word(o, "name"))
            : word(o, "op").equals("seat") ? Seat.pick(p, o)
            : word(o, "op").equals("second") ? dev.skyforge.ai.arms.Second.press(p, word(o, "name").equals("1"))
            : word(o, "op").equals("voyage") ? dev.skyforge.ai.space.Voyage.asked(p, word(o, "stage"), word(o, "name"))
            : word(o, "op").equals("house") ? dev.skyforge.ai.house.Builder.asked(p, word(o, "name"), word(o, "size"), word(o, "material"), o.has("count") ? o.get("count").getAsInt() : 1)
            : word(o, "op").equals("schematic") ? dev.skyforge.ai.house.Builder.drawn(p, o)
            : word(o, "op").equals("fires") && allowed(p) ? refire(p, o)
            : allowed(p) ? make(p, o) : "On this server only operators can design suits. They can change that in skyforge-forge.toml.";
      } catch (RuntimeException e) {
         LogUtils.getLogger().warn("[Skyforge] a design could not be made", e);
         said = "The forge could not make sense of that design.";
      }
      JsonObject back = new JsonObject();
      back.addProperty("t", "answer");
      back.addProperty("id", o.has("id") ? o.get("id").getAsInt() : 0);
      back.addProperty("text", said);
      PacketDistributor.sendToPlayer(p, Note.of(back));
   }

   /** To the player and everyone who sees them. */
   public static void show(ServerPlayer p, JsonObject o) {
      PacketDistributor.sendToPlayersTrackingEntityAndSelf(p, Note.of(o));
   }

   public static void send(ServerPlayer p, JsonObject o) {
      PacketDistributor.sendToPlayer(p, Note.of(o));
   }

   private static boolean allowed(ServerPlayer p) {
      return p.server.isSingleplayerOwner(p.getGameProfile()) || p.hasPermissions(2) || ANYONE.get();
   }

   private static String make(ServerPlayer p, JsonObject o) {
      String name = word(o, "name");
      JsonObject spec = o.has("spec") && o.get("spec").isJsonObject() ? o.getAsJsonObject("spec") : new JsonObject();
      return switch (word(o, "op")) {
         case "suit" -> suit(p, name, spec, !o.has("build") || o.get("build").getAsBoolean(), o.has("machine") && o.get("machine").getAsBoolean());
         case "core" -> newCore(p, name, spec, !o.has("build") || o.get("build").getAsBoolean());
         case "mechanic" -> mechanic(p, name, spec, !o.has("build") || o.get("build").getAsBoolean());
         case "core_look" -> {                     // the two buttons on the Forge's core page
            String id = find(CORES, c -> c.name, name);
            if (id == null || NANO.equals(id) || READY.containsKey(id)) {
               yield "That one keeps its look. Design your own to change it.";
            }
            JsonObject now = CORES.get(id).write();
            boolean design = o.has("design");
            List<String> of = design ? CoreSpec.DESIGNS : CoreSpec.SHAPES;
            String key = design ? "design" : "shape";
            now.addProperty(key, of.get((of.indexOf(now.get(key).getAsString()) + 1) % of.size()));
            CORES.put(id, new CoreSpec(now));
            changed(p);
            yield name + ": " + now.get("shape").getAsString() + " with " + now.get("design").getAsString();
         }
         case "list" -> list();
         case "describe" -> describe(name);
         case "build" -> stock(name) != null ? stock(p, stock(name)) : build(p, name);
         case "print" -> findSuit(name) < 0 ? "There is no designed suit called " + name + ". " + list() : print(p, findSuit(name));
         case "unfit" -> unfit(p, name);
         case "remove" -> remove(p, name);
         default -> "The forge does not know how to do that.";
      };
   }

   /** One design in full, so the designer can rework it. */
   private static String describe(String name) {
      int i = findSuit(name);
      String core = find(CORES, c -> c.name, name), m = find(MECHANICS, Power::name, name);
      JsonObject o = new JsonObject();
      if (i >= 0 && (same(SUITS[i].name, name) || core == null && m == null)) {
         o.addProperty("kind", "suit");
         o.add("spec", SUITS[i].write());
      } else if (core != null) {
         o.addProperty("kind", "core");
         o.add("spec", CORES.get(core).write());
      } else if (m != null) {
         o.addProperty("kind", "mechanic");
         o.add("spec", MECHANICS.get(m).write());
      } else {
         return "Nothing designed is called " + name + ". Stock suits can't be changed, only designed ones. " + list();
      }
      return o.toString();
   }

   private static JsonObject merged(JsonObject old, JsonObject change) {
      JsonObject o = old.deepCopy();
      if (change.has("parts")) {
         o.addProperty("kit", "");                    // the small parts were made to fit the plates it had
      }
      change.entrySet().forEach(e -> o.add(e.getKey(), e.getValue()));
      return o;
   }

   private static boolean same(String a, String b) {
      return a.strip().equalsIgnoreCase(b.strip());
   }

   private static int findSuit(String name) {
      int near = -1;
      for (int i = 0; i < SUITS.length; i++) {
         if (SUITS[i] != null && !name.isEmpty()) {
            if (same(SUITS[i].name, name)) {
               return i;
            }
            near = near < 0 && SUITS[i].name.toLowerCase(Locale.ROOT).contains(name.toLowerCase(Locale.ROOT)) ? i : near;
         }
      }
      return near;
   }

   private static <T> String find(Map<String, T> all, java.util.function.Function<T, String> named, String name) {
      String near = null;
      for (Map.Entry<String, T> e : all.entrySet()) {
         String n = named.apply(e.getValue());
         if (same(n, name)) {
            return e.getKey();
         }
         if (near == null && !name.isEmpty() && n.toLowerCase(Locale.ROOT).contains(name.toLowerCase(Locale.ROOT))) {
            near = e.getKey();
         }
      }
      return near;
   }

   private static String fresh(Map<String, ?> all) {
      int n = 1;
      while (all.containsKey(String.format("d%03d", n))) {
         n++;
      }
      return String.format("d%03d", n);
   }

   private static void changed(ServerPlayer p) {
      Save.touch(p.server);
      PacketDistributor.sendToAllPlayers(Note.of(everything()));
   }

   private static String suit(ServerPlayer p, String change, JsonObject spec, boolean build, boolean machine) {
      int i = change.isEmpty() ? -1 : findSuit(change);
      if (!change.isEmpty() && i < 0) {
         return "There is no designed suit called " + change + ". " + list();
      }
      boolean edit = i >= 0;
      Blueprint b = new Blueprint(edit ? merged(SUITS[i].write(), spec) : spec);
      if (edit && !same(b.name, SUITS[i].name) && findSuit(b.name) >= 0 && same(SUITS[findSuit(b.name)].name, b.name)) {
         return "There is already a suit called " + b.name + ".";
      }
      if (!edit) {
         for (int k = 0; k < SUITS.length && i < 0; k++) {
            i = SUITS[k] == null ? k : -1;
            if (SUITS[k] != null && same(SUITS[k].name, b.name)) {
               return "There is already a suit called " + b.name + ". Change that one, or pick another name.";
            }
         }
         if (i < 0) {
            return "All " + SUITS.length + " design slots are full. Remove one first. " + list();
         }
      }
      if (edit && !same(b.name, SUITS[i].name)) {                // a core that holds it follows it to its new name
         String was = SUITS[i].name;
         CORES.replaceAll((k, c) -> {
            if (c.suit.isEmpty() || !same(c.suit, was)) {
               return c;
            }
            JsonObject o = c.write();
            o.addProperty("suit", b.name);
            return new CoreSpec(o);
         });
      }
      put(i, b);
      changed(p);
      if (edit) {
         refit(p.server, suit(i));
         return b.name + " has been changed, and every copy of it with it.";
      }
      return "Designed " + b.name + ". " + (machine ? print(p, i) : build ? build(p, b.name) : "It is in the forge, ready to build.");
   }

   /** Worn pieces only notice new armour numbers when the piece itself changes. */
   private static void refit(MinecraftServer server, Suit suit) {
      for (ServerPlayer p : server.getPlayerList().getPlayers()) {
         for (EquipmentSlot s : SuitHelper.ARMOR) {
            if (SuitHelper.worn(p, s) == suit) {
               ItemStack old = p.getItemBySlot(s), now = old.copy();
               now.set(EDIT.get(), old.getOrDefault(EDIT.get(), 0) + 1);
               p.setItemSlot(s, now);
            }
         }
         SuitData d = PowerSystem.data(p);
         d.missiles = Math.min(d.missiles, suit.missiles);
         d.weaponIndex = 0;
      }
   }

   private static String newCore(ServerPlayer p, String change, JsonObject spec, boolean build) {
      String id = change.isEmpty() ? null : find(CORES, c -> c.name, change);
      if (!change.isEmpty() && id == null) {
         return "There is no designed core called " + change + ". " + list();
      }
      if (NANO.equals(id)) {
         return "The Nano Core can't be changed, but I can design another one like it.";
      }
      if (id != null && READY.containsKey(id)) {
         return CORES.get(id).name + " is one of Skyforge's own and can't be changed, but I can design another one like it.";
      }
      if (id != null) {
         JsonObject was = CORES.get(id).write();
         JsonObject inner = inside(spec);
         JsonObject o = merged(was, spec);
         o.add("tier", was.get("tier"));          // the item in people's pockets is made for its tier
         CoreSpec c = new CoreSpec(o);
         String also = "";
         if (inner != null) {
            if (c.tier < 3) {
               return c.name + " is too weak to run a nano suit. Design a new core of tier 3 or 4 with the suit inside.";
            }
            boolean had = living(c) >= 0;
            int at = grow(c, inner);
            if (at < 0) {
               return "All " + SUITS.length + " design slots are full, so there is no room for its suit. Remove one first. " + list();
            }
            o.addProperty("suit", SUITS[at].name);
            refit(p.server, suit(at));
            also = had ? " So has the " + SUITS[at].name + " inside it." : " The " + SUITS[at].name + " nano suit now lives inside it; make the core again to get one that holds it.";
         }
         CORES.put(id, new CoreSpec(o));
         changed(p);
         return CORES.get(id).name + " has been changed." + also;
      }
      JsonObject inner = inside(spec);
      if (inner != null) {
         spec.addProperty("tier", Math.max(3, (int)new Spec(spec).number("tier", 3, 1, 4)));     // weaker ones can't run a nano suit
      }
      CoreSpec c = new CoreSpec(spec);
      if (CORES.size() - READY.size() >= MOST) {
         return "The core shelf is full. Remove one first. " + list();
      }
      if (CORES.values().stream().anyMatch(k -> same(k.name, c.name))) {
         return "There is already a core called " + c.name + ". Change that one, or pick another name.";
      }
      if (inner != null) {
         int at = grow(c, inner);
         if (at < 0) {
            return "All " + SUITS.length + " design slots are full, so there is no room for its suit. Remove one first. " + list();
         }
         spec.addProperty("suit", SUITS[at].name);
      }
      CORES.put(fresh(CORES), inner == null ? c : new CoreSpec(spec));
      changed(p);
      return "Designed " + c.name + ". " + (build ? build(p, c.name) : "It is in the forge, ready to build.");
   }

   /** The nano suit asked for inside a core, taken out of the core's own fields. A name only counts if such a suit is there. */
   private static JsonObject inside(JsonObject spec) {
      if (!spec.has("suit")) {
         return null;
      }
      if (spec.get("suit").isJsonObject()) {
         return spec.remove("suit").getAsJsonObject().deepCopy();
      }
      int i = spec.get("suit").isJsonPrimitive() ? findSuit(spec.get("suit").getAsString()) : -1;
      if (i < 0 || !same(SUITS[i].name, spec.get("suit").getAsString()) || !SUITS[i].base.nano()) {
         spec.remove("suit");
      }
      return null;
   }

   /** The slot of the nano suit that lives in this core, or -1. */
   public static int living(CoreSpec c) {
      int i = c == null || c.suit.isEmpty() ? -1 : findSuit(c.suit);
      return i >= 0 && same(SUITS[i].name, c.suit) && SUITS[i].base.nano() ? i : -1;
   }

   /** Designs or changes the suit inside a core, in the core's own light unless something else was asked for. */
   private static int grow(CoreSpec c, JsonObject want) {
      int at = living(c);
      JsonObject o = at >= 0 ? merged(SUITS[at].write(), want) : want;
      Suit body = Suit.byId(new Spec(o).word("body", ""));
      if (body == null || !body.nano() || slot(body) >= 0) {
         o.addProperty("body", c.name.hashCode() % 2 == 0 ? "nova" : "tempest");
      }
      o.addProperty("arrival", "nano");
      o.addProperty("core", 3);
      if (!o.has("glow")) {
         o.addProperty("glow", Spec.hex(c.colour));
      }
      for (int k = 0; k < SUITS.length && at < 0; k++) {
         at = SUITS[k] == null ? k : -1;
      }
      if (at < 0) {
         return -1;
      }
      String name = new Spec(o).title("name", c.name, 24), free = name;
      for (int n = 2; ; n++) {
         int other = findSuit(free);
         if (other < 0 || other == at || !same(SUITS[other].name, free)) {
            break;
         }
         free = name.substring(0, Math.min(name.length(), 21)) + " " + n;
      }
      o.addProperty("name", free);
      put(at, new Blueprint(o));
      return at;
   }

   /** A reactor grown round this core, with its nano suit folded up inside. */
   static ItemStack holding(String id, CoreSpec c, int slot) {
      Map<EquipmentSlot, ItemStack> set = pieces(suit(slot));
      ItemStack chest = set.get(EquipmentSlot.CHEST), seed = new ItemStack(ModContent.NOVA_SEED.get());
      chest.set(ModContent.CORE.get(), c.tier);
      chest.set(CORE_ID.get(), id);
      seed.set(DataComponents.CONTAINER, net.minecraft.world.item.component.ItemContainerContents.fromItems(java.util.stream.Stream.of(SuitHelper.ARMOR).map(set::get).toList()));
      seed.set(CORE_ID.get(), id);                         // so it is still known while the suit is out
      return seed;
   }

   /** The designed core a loaded reactor was grown round, or null. */
   public static CoreSpec heartOf(ItemStack seed) {
      if (seed.has(CORE_ID.get()) && dev.skyforge.deploy.NovaSeedItem.contents(seed).isEmpty()) {
         return core(seed);
      }
      for (ItemStack s : dev.skyforge.deploy.NovaSeedItem.contents(seed)) {
         if (s.has(CORE_ID.get())) {
            CoreSpec c = core(s);
            return living(c) >= 0 ? c : null;
         }
      }
      return null;
   }

   private static String mechanic(ServerPlayer p, String change, JsonObject spec, boolean build) {
      String id = change.isEmpty() ? null : find(MECHANICS, Power::name, change);
      if (!change.isEmpty() && id == null) {
         return "There is no mechanic called " + change + ". " + list();
      }
      Power m = Power.read(id == null ? spec : merged(MECHANICS.get(id).write(), spec));
      if (m == null) {
         return "That mechanic has no effect the suits understand.";
      }
      if (id == null && MECHANICS.size() >= MOST) {
         return "The mechanics shelf is full. Remove one first. " + list();
      }
      if (id == null && MECHANICS.values().stream().anyMatch(k -> same(k.name(), m.name()))) {
         return "There is already a mechanic called " + m.name() + ". Change that one, or pick another name.";
      }
      MECHANICS.put(id == null ? fresh(MECHANICS) : id, m);
      changed(p);
      return id != null ? m.name() + " has been changed." : "Designed " + m.name() + ". " + (build ? build(p, m.name()) : "It is in the forge, ready to fit.");
   }

   private static String build(ServerPlayer p, String name) {
      int i = findSuit(name);
      if (i >= 0 && (same(SUITS[i].name, name) || find(CORES, c -> c.name, name) == null)) {
         return assemble(p, i);
      }
      String core = find(CORES, c -> c.name, name);
      if (core != null) {
         CoreSpec c = CORES.get(core);
         if (core.equals(NANO) && !p.getAbilities().instabuild) {
            return "In survival the Nano Core is crafted: four nanoweave round a star core.";
         }
         int inner = living(c);
         if (inner >= 0) {
            String missing = pay(p, SUITS[inner]);
            if (missing != null) {
               return missing;
            }
            PowerSystem.data(p).setEnergy(suit(inner), 1000000, suit(inner).capacity);
            give(p, holding(core, c, inner));
            dev.skyforge.ai.heart.Made.add(p);
            return c.name + " is in the inventory with the " + SUITS[inner].name + " nano suit inside it. Right-click it to wear it as a heart, then press X to suit up and hold R to fold it away.";
         }
         ItemStack stack = coreItem(core, c.tier);
         if (SuitHelper.active(p) != null && !SuitHelper.socket(p).isEmpty() && CoreFit.install(p, stack)) {
            return c.name + " is fitted to the " + SuitHelper.active(p).displayName + ".";
         }
         give(p, stack);
         return c.name + " is in the inventory.";
      }
      String m = find(MECHANICS, Power::name, name);
      if (m != null) {
         ItemStack socket = SuitHelper.socket(p);
         if (socket.isEmpty()) {
            return MECHANICS.get(m).name() + " is saved. Put a suit on and it can be fitted.";
         }
         List<String> now = new ArrayList<>(socket.getOrDefault(FITTED.get(), List.<String>of()));
         now.removeIf(k -> !MECHANICS.containsKey(k));
         if (now.contains(m)) {
            return MECHANICS.get(m).name() + " is already fitted to this suit.";
         }
         if (now.size() + dev.skyforge.ai.gear.Gear.in(socket).size() >= dev.skyforge.ai.gear.Gear.SLOTS) {
            return "All three module slots of this suit are full. Take one out first.";
         }
         now.add(m);
         socket.set(FITTED.get(), List.copyOf(now));
         PowerSystem.sound(p, ModContent.SERVO.get(), 1, 1.2F);
         Power power = MECHANICS.get(m);
         return power.name() + " is fitted to the " + SuitHelper.active(p).displayName + ". It works " + power.when() + ".";
      }
      return "Nothing designed is called " + name + ". " + list();
   }

   /** Takes the parts for a suit if this world asks for them; says what is missing, or null when all is well. */
   private static String pay(ServerPlayer p, Blueprint b) {
      if (!MATERIALS.get() || p.getAbilities().instabuild) {
         return null;
      }
      List<Blueprints.Cost> costs = Blueprints.assemble(b.base);
      for (Blueprints.Cost c : costs) {
         if (p.getInventory().countItem(c.item()) < c.count()) {
            return b.name + " needs " + c.count() + " " + new ItemStack(c.item()).getHoverName().getString() + " to build.";
         }
      }
      for (Blueprints.Cost c : costs) {
         p.getInventory().clearOrCountMatchingItems(s -> s.is(c.item()), c.count(), p.inventoryMenu.getCraftSlots());
      }
      return null;
   }

   static ItemStack coreItem(String id, int tier) {
      ItemStack s = new ItemStack(id.equals(NANO) ? NANO_CORE.get() : CORE_ITEMS.get(Math.clamp(tier, 1, 4) - 1).get());
      s.set(CORE_ID.get(), id);
      return s;
   }

   static Map<EquipmentSlot, ItemStack> pieces(Suit suit) {
      Map<EquipmentSlot, ItemStack> out = new java.util.EnumMap<>(EquipmentSlot.class);
      Blueprint b = of(suit);
      ModContent.ARMOR.get(suit).forEach((type, item) -> {
         ItemStack s = new ItemStack(item.get());
         s.set(DataComponents.MAX_DAMAGE, type.getDurability(suit.durability));
         if (type.getSlot() == EquipmentSlot.CHEST) {
            s.set(ModContent.CORE.get(), b != null ? b.core : suit.coreTier());
         }
         out.put(type.getSlot(), s);
      });
      return out;
   }

   /** The same pieces with another core in the chest. */
   static Map<EquipmentSlot, ItemStack> cored(Map<EquipmentSlot, ItemStack> pieces, int tier, String core) {
      if (tier > 0) {
         pieces.get(EquipmentSlot.CHEST).set(ModContent.CORE.get(), tier);
         if (!core.isEmpty()) {
            pieces.get(EquipmentSlot.CHEST).set(CORE_ID.get(), core);
         }
      }
      return pieces;
   }

   /** New fires for a design: the first two in its list of weapons. */
   /** A colour: empty leaves it as it is, "suit" goes back to the one it came with. */
   private static void colour(JsonObject o, String key, String rgb) {
      if (rgb.equals("suit")) {
         o.remove(key);
      } else if (rgb.matches("#?[0-9a-fA-F]{6}")) {
         o.addProperty(key, rgb.replace("#", ""));
      }
   }

   static String refire(ServerPlayer p, JsonObject o) {
      dev.skyforge.suit.Suit worn = dev.skyforge.suit.SuitHelper.active(p);
      int slot = word(o, "name").isEmpty() ? worn == null ? -1 : slot(worn) : findSuit(word(o, "name"));
      if (slot < 0 || SUITS[slot] == null) {
         return "Only designed suits can change their fires. " + list();
      }
      String one = Seat.weapon(word(o, "first")), two = Seat.weapon(word(o, "second"));
      var now = suit(slot).weapons;
      fires(p, slot, one.isEmpty() ? now.get(0).name().toLowerCase(Locale.ROOT) : one, two.isEmpty() ? now.size() > 1 ? now.get(1).name().toLowerCase(Locale.ROOT) : "" : two,
         word(o, "first_colour"), word(o, "second_colour"), word(o, "flight_colour"));
      return SUITS[slot].name + " has its new fires.";
   }

   static void fires(ServerPlayer p, int slot, String primary, String secondary, String one, String two, String jets) {
      JsonObject was = SUITS[slot].write(), now = was.deepCopy();
      com.google.gson.JsonArray list = new com.google.gson.JsonArray();
      list.add(primary);
      if (!secondary.isEmpty() && !secondary.equals("none")) {
         list.add(secondary);
      }
      now.add("weapons", list);
      colour(now, "primary_fire_colour", one);
      colour(now, "secondary_fire_colour", two);
      colour(now, "flame", jets);
      Blueprint b = new Blueprint(now);
      if (!b.write().equals(was)) {
         put(slot, b);
         changed(p);
      }
   }

   static Map<String, CoreSpec> ready0() {
      return READY;
   }

   /** Send a finished suit onto the player. False when one is already on its way. */
   static boolean wear(ServerPlayer p, int slot) {
      return wear(p, suit(slot), false);
   }

   /** {@code inside}: they are standing in the machine, which puts it on them plate by plate. */
   static boolean wear(ServerPlayer p, Suit suit, boolean inside) {
      return wear(p, suit, inside, 0, "");
   }

   /** With the core that was picked for it, if one was. */
   static boolean wear(ServerPlayer p, Suit suit, boolean inside, int tier, String core) {
      SuitData d = PowerSystem.data(p);
      if (d.deploying != null) {
         return false;
      }
      PowerSystem.setFlying(p, false);
      StoredSuit kit = new StoredSuit(suit);
      kit.pieces.putAll(cored(pieces(suit), tier, core));
      d.setEnergy(suit, 1000000, suit.capacity);
      d.deploying = kit;                          // Skyforge flies the pieces in and puts them on
      d.deployTick = 0;
      d.onCradle = inside;
      PowerSystem.sound(p, ModContent.SERVO.get(), 1, 1);
      PowerSystem.sound(p, SoundEvents.BEACON_ACTIVATE, 0.8F, 1.4F);
      return true;
   }

   private static String assemble(ServerPlayer p, int slot) {
      Blueprint b = SUITS[slot];
      if (PowerSystem.data(p).deploying != null) {
         return "A suit is already on its way. Try again in a moment.";
      }
      String missing = pay(p, b);
      if (missing != null) {
         return missing;
      }
      wear(p, slot);
      dev.skyforge.ai.heart.Made.add(p);
      return b.name + " is assembling around them now, with a core fitted.";
   }

   /** Print a suit in a Suit Printer near the player, setting one up if there is none. */
   private static String print(ServerPlayer p, int slot) {
      Blueprint b = SUITS[slot];
      PrinterBlock.Machine free = null;
      boolean any = false;
      BlockPos here = p.blockPosition();
      for (int cx = here.getX() - 24 >> 4; cx <= here.getX() + 24 >> 4; cx++) {
         for (int cz = here.getZ() - 24 >> 4; cz <= here.getZ() + 24 >> 4; cz++) {
            for (BlockEntity e : p.serverLevel().getChunk(cx, cz).getBlockEntities().values()) {
               if (e instanceof PrinterBlock.Machine m && m.getBlockPos().closerThan(here, 24)) {
                  any = true;
                  boolean near = free == null || m.getBlockPos().distSqr(here) < free.getBlockPos().distSqr(here);
                  free = m.suit() == null && near ? m : free;
               }
            }
         }
      }
      if (free == null && any) {
         return b.name + " is saved, but the Suit Printer still has a suit in it. Use the machine to take that one, then print again.";
      }
      boolean own = p.getAbilities().instabuild;
      if (free == null && !own && p.getInventory().countItem(PRINTER_ITEM.get()) == 0) {
         return b.name + " is saved. Printing it takes a Suit Printer: craft one (it needs netherite) and place it, or carry it with you.";
      }
      BlockPos at = free != null ? free.getBlockPos() : spot(p);
      if (at == null && !own) {
         return b.name + " is saved. There is no room here for the Suit Printer. Place it somewhere open and print again.";
      }
      if (at == null) {
         give(p, new ItemStack(PRINTER_ITEM.get()));
         return b.name + " is saved. There is no room here for the Suit Printer, so it is in the inventory: place it somewhere open and print again.";
      }
      String missing = pay(p, b);
      if (missing != null) {
         return missing;
      }
      if (free == null) {
         if (!own) {
            p.getInventory().clearOrCountMatchingItems(s -> s.is(PRINTER_ITEM.get()), 1, p.inventoryMenu.getCraftSlots());
         }
         p.level().setBlockAndUpdate(at, PRINTER.get().defaultBlockState());
         free = p.level().getBlockEntity(at) instanceof PrinterBlock.Machine m ? m : null;
      }
      if (free == null) {
         return "The Suit Printer could not be set up here.";
      }
      free.begin(p, slot, MATERIALS.get() && !p.getAbilities().instabuild);
      int far = (int)Math.sqrt(at.distSqr(p.blockPosition()));
      return "The Suit Printer" + (far > 7 ? ", " + far + " blocks away," : "") + " is building " + b.name + " now. It takes " + PrinterBlock.TIME / 20 + " seconds. Then they pick its core and its fires, and step into it to put it on.";
   }

   /** Open ground near the player, in front of them if possible. */
   private static BlockPos spot(ServerPlayer p) {
      var level = p.serverLevel();
      BlockPos best = null;
      double least = Double.MAX_VALUE;
      BlockPos want = BlockPos.containing(p.position().add(net.minecraft.world.phys.Vec3.directionFromRotation(0, p.getYRot()).scale(3)));
      for (BlockPos at : BlockPos.betweenClosed(p.blockPosition().offset(-5, -2, -5), p.blockPosition().offset(5, 2, 5))) {
         if (at.closerThan(p.blockPosition(), 2) || !level.getBlockState(at).canBeReplaced() || !level.getFluidState(at).isEmpty()
            || !level.getBlockState(at.below()).isFaceSturdy(level, at.below(), Direction.UP) || !p.mayInteract(level, at)) {
            continue;
         }
         int shut = 0;
         for (BlockPos k : BlockPos.betweenClosed(at.offset(-1, 0, -1), at.offset(1, 2, 1))) {
            boolean solid = !level.getBlockState(k).getCollisionShape(level, k).isEmpty();
            shut += !solid ? 0 : k.getX() == at.getX() && k.getZ() == at.getZ() ? 100 : 1;
         }
         double score = at.distSqr(want) + shut * 3;
         if (shut < 100 && score < least) {
            least = score;
            best = at.immutable();
         }
      }
      return best;
   }

   /** One of Skyforge's own suits, by its name. */
   public static Suit stock(String name) {
      for (Suit s : Suit.values()) {
         if (slot(s) < 0 && s != Suit.RIG && s.displayName.equalsIgnoreCase(name.strip())) {
            return s;
         }
      }
      return null;
   }

   private static String stock(ServerPlayer p, Suit s) {
      if (!p.getAbilities().instabuild) {
         return s.displayName + " is made at the Workshop in survival. In creative I can put it on them straight away.";
      }
      return wear(p, s, false) ? s.displayName + " is on its way." : "A suit is already on its way. Try again in a moment.";
   }

   private static String unfit(ServerPlayer p, String name) {
      ItemStack socket = SuitHelper.socket(p);
      List<String> now = new ArrayList<>(socket.getOrDefault(FITTED.get(), List.<String>of()));
      String m = find(MECHANICS, Power::name, name);
      if (now.isEmpty() || (!name.isEmpty() && !now.remove(m))) {
         return "This suit has no fitted mechanic" + (name.isEmpty() ? "s." : " called " + name + ".");
      }
      if (name.isEmpty()) {
         now.clear();
      }
      socket.set(FITTED.get(), List.copyOf(now));
      return "Taken off the suit.";
   }

   private static String remove(ServerPlayer p, String name) {
      for (int i = 0; i < SUITS.length; i++) {
         if (SUITS[i] != null && same(SUITS[i].name, name)) {
            if (untouched(i)) {
               return SUITS[i].name + " comes with Skyforge and stays.";
            }
            put(i, null);
            changed(p);
            refit(p.server, suit(i));
            return name + " has been removed. " + (i >= FIRST ? SUITS[i].name + " is back as it first was." : "Any pieces of it are now blank frames.");
         }
      }
      String core = find(CORES, c -> c.name, name), m = find(MECHANICS, Power::name, name);
      if (NANO.equals(core)) {
         return "The Nano Core is part of the suits and stays.";
      }
      if (core != null && READY.containsKey(core)) {
         return name + " is one of Skyforge's own cores and stays.";
      }
      if (core != null && same(CORES.get(core).name, name)) {
         CORES.remove(core);
      } else if (m != null && same(MECHANICS.get(m).name(), name)) {
         MECHANICS.remove(m);
      } else {
         return "To remove a design I need its exact name. " + list();
      }
      changed(p);
      return name + " has been removed.";
   }

   public static String list() {
      List<String> suits = made().stream().map(s -> s.displayName).toList();
      return "Designed suits: " + (suits.isEmpty() ? "none" : String.join(", ", suits))
         + ". Cores: " + (CORES.isEmpty() ? "none" : String.join(", ", CORES.values().stream().map(c -> c.name).toList()))
         + ". Mechanics: " + (MECHANICS.isEmpty() ? "none" : String.join(", ", MECHANICS.values().stream().map(Power::name).toList())) + ".";
   }

   static void give(ServerPlayer p, ItemStack stack) {
      if (!stack.isEmpty() && !p.getInventory().add(stack)) {
         p.drop(stack, false);
      }
   }

   private static void armour(ItemAttributeModifierEvent e) {
      if (e.getItemStack().getItem() instanceof SuitArmorItem a && slot(a.suit) >= 0) {
         Suit s = a.suit;
         int points = switch (a.getType()) {
            case HELMET -> s.helmet;
            case CHESTPLATE -> s.chest;
            case LEGGINGS -> s.legs;
            default -> s.boots;
         };
         ResourceLocation id = ResourceLocation.withDefaultNamespace("armor." + a.getType().getName());
         EquipmentSlotGroup g = EquipmentSlotGroup.bySlot(a.getEquipmentSlot());
         e.replaceModifier(Attributes.ARMOR, new AttributeModifier(id, points, AttributeModifier.Operation.ADD_VALUE), g);
         e.replaceModifier(Attributes.ARMOR_TOUGHNESS, new AttributeModifier(id, s.toughness, AttributeModifier.Operation.ADD_VALUE), g);
         e.replaceModifier(Attributes.KNOCKBACK_RESISTANCE, new AttributeModifier(id, s.knockback, AttributeModifier.Operation.ADD_VALUE), g);
      }
   }

   /** The designs, kept in the world's own save. */
   static final class Save extends SavedData {
      private static final Factory<Save> KIND = new Factory<>(Save::new, (tag, r) -> {
         JsonObject o = parse(new String(tag.getByteArray("json"), java.nio.charset.StandardCharsets.UTF_8));
         if (o != null) {
            fill(o);
         }
         Save s = new Save();
         s.json = o == null ? s.json : o.toString();
         return s;
      });
      /** Its own copy: the live list is emptied when a world is left, and the last save comes after that. */
      private String json = "{}";

      static void load(MinecraftServer server) {
         clear();
         try {
            server.overworld().getDataStorage().computeIfAbsent(KIND, "skyforge_designs");
         } catch (RuntimeException e) {
            LogUtils.getLogger().error("[Skyforge] this world's saved designs could not be read", e);
         }
      }

      static void touch(MinecraftServer server) {
         server.overworld().getDataStorage().computeIfAbsent(KIND, "skyforge_designs").keep(everything().toString());
      }

      private void keep(String now) {
         json = now;
         setDirty();
      }

      @Override
      public CompoundTag save(CompoundTag tag, HolderLookup.Provider registries) {
         // NBT text stops at 64 KB, so it goes in as bytes
         tag.putByteArray("json", json.getBytes(java.nio.charset.StandardCharsets.UTF_8));
         return tag;
      }
   }
}
