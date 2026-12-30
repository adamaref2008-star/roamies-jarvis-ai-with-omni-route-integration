package dev.skyforge.ai.gear;

import com.mojang.serialization.Codec;
import dev.skyforge.ai.forge.Power;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Supplier;
import net.minecraft.core.component.DataComponentType;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.MobCategory;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.registries.DeferredItem;
import net.neoforged.neoforge.registries.DeferredRegister;

/** Modules that slot into any suit's chest piece, and the metals, chips and tools that go with them. */
public final class Gear {
   private static final String ID = "skyforge";
   public static final int SLOTS = 3;
   private static final DeferredRegister.Items ITEMS = DeferredRegister.createItems(ID);
   private static final DeferredRegister<DataComponentType<?>> PARTS = DeferredRegister.create(Registries.DATA_COMPONENT_TYPE, ID);
   public static final Supplier<DataComponentType<List<String>>> MODULES = PARTS.register("modules",
      () -> DataComponentType.<List<String>>builder().persistent(Codec.STRING.listOf()).networkSynchronized(ByteBufCodecs.STRING_UTF8.apply(ByteBufCodecs.list())).build());

   private static final DeferredRegister<EntityType<?>> ENTITIES = DeferredRegister.create(Registries.ENTITY_TYPE, ID);
   public static final Supplier<EntityType<Guard>> GUARD = ENTITIES.register("guard", () -> EntityType.Builder.of(Guard::new, MobCategory.MISC).sized(0.6F, 1.95F).eyeHeight(1.62F).clientTrackingRange(10).build("skyforge:guard"));
   public static final DeferredItem<Item> GUARD_CORE = ITEMS.register("guard_core", () -> new Tools.GuardCore(new Item.Properties().stacksTo(4)));

   /** One module: a power on a key, or a disc that is always at work. */
   public record Module(String id, String name, String about, Power power, float force, float swift, float guard) {
   }

   private static final Map<String, Module> ALL = new LinkedHashMap<>();
   private static final Map<String, DeferredItem<Item>> MODULE_ITEMS = new LinkedHashMap<>();
   private static final List<DeferredItem<Item>> OTHERS = new ArrayList<>();

   static {
      module("tether", "Tether", "Fires a cable and reels you to a block, or a creature to you", "aim", 6, 1, 2, 2, 30, "tether");
      module("blackout", "Blackout", "A pulse that stalls machines and mobs, and drains other suits", "around", 7, 10, 6, 25, 160, "blackout");
      module("rime", "Rime Charge", "Bursts into frost where you look and freezes what it catches", "aim", 6, 5, 7, 14, 90, "freeze");
      module("torch", "Torch", "Two seconds of fire from the palms", "aim", 6, 7, 2, 9, 80, "torch");
      module("hush", "Hush", "A wall of sound that slows, weakens and dazes", "around", 6, 9, 6, 16, 90, "hush");
      module("shade", "Shade", "Bends light round you; mobs lose track of you", "self", 5, 24, 14, 40, 180, "veil");
      module("lodestone", "Lodestone", "Drags foes and loose items to you", "around", 7, 12, 3, 8, 60, "pull", "magnet");
      module("cutter", "Cutter", "A red beam that mines whatever you point at", "aim", 6, 1, 4, 5, 90, "cutter");
      module("dazzle", "Dazzle", "Throws bright flares that blind foes and turn shots away", "around", 5, 12, 5, 18, 70, "flares", "deflect");
      module("hornet", "Hornet Rack", "Six small missiles from the shoulders that split between targets", "aim", 10, 14, 1, 15, 140, "missiles");
      disc("force_disc", "Force Disc", "+3 punch and 15% harder weapons", 1, 0, 0);
      disc("swift_disc", "Swift Disc", "15% faster flight", 0, 1, 0);
      disc("guard_disc", "Guard Disc", "+4 armour and +2 toughness", 0, 0, 1);
      for (String part : new String[]{"hardsteel_blend", "hardsteel_ingot", "carbon_weave", "control_chip", "advanced_chip"}) {
         OTHERS.add(ITEMS.registerSimpleItem(part));
      }
      OTHERS.add(ITEMS.register("field_cell", () -> new Tools.FieldCell(new Item.Properties().stacksTo(16))));
      OTHERS.add(ITEMS.register("wrist_emitter", () -> new Tools.WristEmitter(new Item.Properties().durability(300))));
      OTHERS.add(GUARD_CORE);
      OTHERS.add(ITEMS.register("service_key", () -> new Tools.ServiceKey(new Item.Properties().stacksTo(1))));
   }

   private Gear() {
   }

   private static void module(String id, String name, String about, String where, int strength, int radius, int seconds, float cooldown, int energy, String... effects) {
      add(new Module(id + "_module", name + " Module", about, new Power(name, "key", where, List.of(effects), strength, radius, seconds, cooldown, energy), 0, 0, 0));
   }

   private static void disc(String id, String name, String about, float force, float swift, float guard) {
      add(new Module(id, name, about, null, force, swift, guard));
   }

   private static void add(Module m) {
      ALL.put(m.id, m);
      MODULE_ITEMS.put(m.id, ITEMS.register(m.id, () -> new Tools.ModuleItem(m, new Item.Properties().stacksTo(16))));
   }

   public static void register(IEventBus bus) {
      ITEMS.register(bus);
      PARTS.register(bus);
      ENTITIES.register(bus);
      bus.addListener((net.neoforged.neoforge.event.entity.EntityAttributeCreationEvent e) -> e.put(GUARD.get(), Guard.stats().build()));
      Running.listen();
   }

   public static List<Item> items() {
      List<Item> out = new ArrayList<>();
      MODULE_ITEMS.values().forEach(i -> out.add(i.get()));
      OTHERS.forEach(i -> out.add(i.get()));
      return out;
   }

   public static List<Module> in(ItemStack chest) {
      return chest.getOrDefault(MODULES.get(), List.<String>of()).stream().map(ALL::get).filter(java.util.Objects::nonNull).toList();
   }

   /** Only a suit with power runs its modules. */
   public static List<Module> working(LivingEntity e) {
      return SuitHelper.powered(e) ? in(SuitHelper.socket(e)) : List.of();
   }

   public static float force(LivingEntity e) {
      return (float)working(e).stream().mapToDouble(Module::force).sum();
   }

   public static int swift(LivingEntity e) {
      return (int)working(e).stream().mapToDouble(Module::swift).sum();
   }

   public static float guard(LivingEntity e) {
      return (float)working(e).stream().mapToDouble(Module::guard).sum();
   }

   static boolean fit(ServerPlayer p, ItemStack held, Module m) {
      ItemStack chest = SuitHelper.socket(p);
      Suit suit = SuitHelper.active(p);
      if (suit == null || chest.isEmpty()) {
         PowerSystem.message(p, "Put on a suit first");
         return false;
      }
      List<String> now = new ArrayList<>(chest.getOrDefault(MODULES.get(), List.<String>of()));
      if (now.contains(m.id) && m.power != null) {
         PowerSystem.message(p, m.name + " is already fitted");
         return false;
      }
      if (now.size() >= SLOTS) {
         PowerSystem.message(p, "All " + SLOTS + " module slots are full - use a Service Key to empty them");
         return false;
      }
      now.add(m.id);
      chest.set(MODULES.get(), List.copyOf(now));
      held.consume(1, p);
      PowerSystem.sound(p, ModContent.CORE_INSERT.get(), 0.8F, 1.5F);
      PowerSystem.message(p, m.name + " fitted (" + now.size() + "/" + SLOTS + ")");
      return true;
   }

   static boolean empty(ServerPlayer p) {
      ItemStack chest = SuitHelper.socket(p);
      List<String> now = chest.getOrDefault(MODULES.get(), List.<String>of());
      if (now.isEmpty()) {
         PowerSystem.message(p, chest.isEmpty() ? "Put on a suit first" : "No modules fitted");
         return false;
      }
      chest.remove(MODULES.get());
      for (String id : now) {
         DeferredItem<Item> i = MODULE_ITEMS.get(id);
         if (i != null) {
            ItemStack s = new ItemStack(i.get());
            if (!p.getInventory().add(s)) {
               p.drop(s, false);
            }
         }
      }
      PowerSystem.sound(p, ModContent.CORE_EJECT.get(), 0.8F, 1.3F);
      PowerSystem.message(p, "Modules taken out");
      return true;
   }
}
