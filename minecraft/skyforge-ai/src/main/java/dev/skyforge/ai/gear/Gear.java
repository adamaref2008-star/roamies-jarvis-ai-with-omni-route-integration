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

   public static final Supplier<EntityType<Decoy>> DECOY = ENTITIES.register("decoy", () -> EntityType.Builder.of(Decoy::new, MobCategory.MISC).sized(0.6F, 1.95F).eyeHeight(1.62F).clientTrackingRange(10).noSave().noSummon().build("skyforge:decoy"));
   public static final Supplier<EntityType<dev.skyforge.ai.heart.ParkedSuit>> PARKED = ENTITIES.register("parked_suit", () -> EntityType.Builder.<dev.skyforge.ai.heart.ParkedSuit>of(dev.skyforge.ai.heart.ParkedSuit::new, MobCategory.MISC)
      .sized(0.6F, 1.95F).eyeHeight(1.62F).clientTrackingRange(10).updateInterval(1).noSummon().build("skyforge:parked_suit"));
   public static final Supplier<EntityType<dev.skyforge.ai.heart.StandIn>> STAND_IN = ENTITIES.register("stand_in", () -> EntityType.Builder.<dev.skyforge.ai.heart.StandIn>of(dev.skyforge.ai.heart.StandIn::new, MobCategory.MISC)
      .sized(0.6F, 1.4F).eyeHeight(1.2F).clientTrackingRange(10).noSave().noSummon().build("skyforge:stand_in"));
   public static final Supplier<DataComponentType<Integer>> LEVEL = PARTS.register("suit_level",
      () -> DataComponentType.<Integer>builder().persistent(Codec.INT).networkSynchronized(ByteBufCodecs.VAR_INT).build());
   public static final int TOP = 4;
   private static final DeferredRegister.Blocks BLOCKS = DeferredRegister.createBlocks(ID);
   private static final DeferredRegister<net.minecraft.world.level.block.entity.BlockEntityType<?>> PLATES = DeferredRegister.create(Registries.BLOCK_ENTITY_TYPE, ID);
   public static final net.neoforged.neoforge.registries.DeferredBlock<dev.skyforge.ai.heart.SuitStand> STAND = BLOCKS.register("suit_stand", () -> new dev.skyforge.ai.heart.SuitStand(
      net.minecraft.world.level.block.state.BlockBehaviour.Properties.of().strength(3).requiresCorrectToolForDrops().sound(net.minecraft.world.level.block.SoundType.METAL).noOcclusion().lightLevel(s -> 11)));
   public static final Supplier<net.minecraft.world.level.block.entity.BlockEntityType<dev.skyforge.ai.heart.SuitStand.Plate>> STAND_ENTITY = PLATES.register("suit_stand",
      () -> net.minecraft.world.level.block.entity.BlockEntityType.Builder.of(dev.skyforge.ai.heart.SuitStand.Plate::new, STAND.get()).build(null));

   /** One module: a power on a key, or a disc that is always at work. */
   public record Module(String id, String name, String about, Power power, float force, float swift, float guard) {
   }

   private static final Map<String, Module> ALL = new LinkedHashMap<>();
   private static final Map<String, DeferredItem<Item>> MODULE_ITEMS = new LinkedHashMap<>();
   private static final List<DeferredItem<Item>> OTHERS = new ArrayList<>();

   @SuppressWarnings("unchecked")
   private static DeferredItem<Item> plain(DeferredItem<?> i) {
      return (DeferredItem<Item>)i;
   }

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
      module("scale", "Scale", "Shrinks you to slip through a gap; crouch as you use it to grow into a giant", "self", 1, 1, 1, 1.5F, 20, "resize");
      module("mirage", "Mirage", "Sends out three copies of you that mobs chase instead", "around", 5, 20, 10, 25, 120, "mirage");
      module("grip", "Grip", "Lifts a creature in front of you. Swing or use it again to throw it", "self", 6, 1, 6, 0.5F, 60, "grip");
      module("edge", "Edge", "Blades of light from both wrists that cut everything in front of you", "self", 6, 1, 15, 25, 90, "edge");
      module("blink", "Blink", "Jumps you to where you look in an instant", "self", 7, 1, 1, 6, 70, "blink");
      module("strider", "Strider Arms", "Two to eight mechanical arms unfold from your back. They hit what comes close, knock arrows away and break falls. Press = to pick how many and what they do", "self", 1, 1, 1, 1.5F, 20, "strider");
      module("goliath", "Goliath Frame", "A giant walking frame builds itself round your suit. Hits hard, breaks any fall, lifts blocks and creatures. Can't fly", "self", 1, 1, 1, 2.5F, 60, "goliath");
      disc("force_disc", "Force Disc", "+3 punch and 15% harder weapons", 1, 0, 0);
      disc("swift_disc", "Swift Disc", "15% faster flight", 0, 1, 0);
      disc("guard_disc", "Guard Disc", "+4 armour and +2 toughness", 0, 0, 1);
      disc("mender_disc", "Mender Disc", "Slowly repairs every piece of the suit you wear", 0, 0, 0);
      disc("autopilot_module", "Autopilot Module", "For nano suits. The suit can fight, build and patrol by itself. Press ; to start it, and pick what it may do in the Suit menu", 0, 0, 0);
      disc("remote_module", "Remote Module", "Not needed any more: every normal suit answers the remote key now", 0, 0, 0);
      for (String part : new String[]{"hardsteel_blend", "hardsteel_ingot", "carbon_weave", "control_chip", "advanced_chip"}) {
         OTHERS.add(ITEMS.registerSimpleItem(part));
      }
      OTHERS.add(ITEMS.register("field_cell", () -> new Tools.FieldCell(new Item.Properties().stacksTo(16))));
      OTHERS.add(ITEMS.register("wrist_emitter", () -> new Tools.WristEmitter(new Item.Properties().durability(300))));
      OTHERS.add(GUARD_CORE);
      OTHERS.add(ITEMS.register("upgrade_kit", () -> new Tools.UpgradeKit(new Item.Properties().stacksTo(16))));
      OTHERS.add(ITEMS.register("core_flush", () -> new Tools.Dose("Clears core sickness and the Ember Serum", Body::flush, new Item.Properties().stacksTo(16))));
      OTHERS.add(ITEMS.register("ember_serum", () -> new Tools.Dose("Three minutes of healing, fire in your fists and no fear of flames. Stay out of water", Body::ember, new Item.Properties().stacksTo(16))));
      OTHERS.add(ITEMS.register("glazed_doughnut", () -> new Item(new Item.Properties().food(new net.minecraft.world.food.FoodProperties.Builder().nutrition(6).saturationModifier(0.7F).fast()
         .effect(() -> new net.minecraft.world.effect.MobEffectInstance(net.minecraft.world.effect.MobEffects.MOVEMENT_SPEED, 200), 1).build()))));
      OTHERS.add(ITEMS.register("breaker_hammer", () -> new Tools.Breaker(new Item.Properties().durability(900).attributes(net.minecraft.world.item.SwordItem.createAttributes(Tools.HARDSTEEL, 7, -3.1F)))));
      OTHERS.add(ITEMS.register("hardsteel_sword", () -> new net.minecraft.world.item.SwordItem(Tools.HARDSTEEL, new Item.Properties().attributes(net.minecraft.world.item.SwordItem.createAttributes(Tools.HARDSTEEL, 3, -2.4F)))));
      OTHERS.add(ITEMS.register("hardsteel_pickaxe", () -> new net.minecraft.world.item.PickaxeItem(Tools.HARDSTEEL, new Item.Properties().attributes(net.minecraft.world.item.PickaxeItem.createAttributes(Tools.HARDSTEEL, 1, -2.8F)))));
      OTHERS.add(ITEMS.register("hardsteel_axe", () -> new net.minecraft.world.item.AxeItem(Tools.HARDSTEEL, new Item.Properties().attributes(net.minecraft.world.item.AxeItem.createAttributes(Tools.HARDSTEEL, 5, -3)))));
      OTHERS.add(ITEMS.register("hardsteel_shovel", () -> new net.minecraft.world.item.ShovelItem(Tools.HARDSTEEL, new Item.Properties().attributes(net.minecraft.world.item.ShovelItem.createAttributes(Tools.HARDSTEEL, 1.5F, -3)))));
      OTHERS.add(ITEMS.register("hardsteel_hoe", () -> new net.minecraft.world.item.HoeItem(Tools.HARDSTEEL, new Item.Properties().attributes(net.minecraft.world.item.HoeItem.createAttributes(Tools.HARDSTEEL, -3, 0)))));
      OTHERS.add(plain(ITEMS.registerSimpleBlockItem(STAND)));
      OTHERS.add(ITEMS.register("suit_hall", () -> new dev.skyforge.ai.heart.HallKit(new Item.Properties().stacksTo(4))));
      OTHERS.add(ITEMS.register("service_key", () -> new Tools.ServiceKey(new Item.Properties().stacksTo(1))));
   }

   private Gear() {
   }

   private static void module(String id, String name, String about, String where, int strength, int radius, int seconds, float cooldown, int energy, String... effects) {
      add(new Module(id + "_module", name.endsWith("Arms") || name.endsWith("Frame") ? name : name + " Module", about, new Power(name, "key", where, List.of(effects), strength, radius, seconds, cooldown, energy), 0, 0, 0));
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
      BLOCKS.register(bus);
      PLATES.register(bus);
      ENTITIES.register(bus);
      dev.skyforge.ai.arms.Guns.register(bus);
      bus.addListener((net.neoforged.neoforge.event.entity.EntityAttributeCreationEvent e) -> {
         e.put(GUARD.get(), Guard.stats().build());
         e.put(DECOY.get(), Guard.stats().build());
         e.put(STAND_IN.get(), net.minecraft.world.entity.decoration.ArmorStand.createAttributes().build());
         e.put(PARKED.get(), net.minecraft.world.entity.decoration.ArmorStand.createAttributes().build());
      });
      Body.register(bus);
      Stance.register(bus);
      Goliath.register(bus);
      dev.skyforge.ai.heart.Heart.register(bus);
      Running.listen();
   }

   public static List<Item> items() {
      List<Item> out = new ArrayList<>();
      MODULE_ITEMS.forEach((id, i) -> {
         if (!id.equals("remote_module")) {
            out.add(i.get());
         }
      });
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

   public static boolean has(LivingEntity e, String id) {
      return working(e).stream().anyMatch(m -> m.id.equals(id));
   }

   public static float force(LivingEntity e) {
      return (float)working(e).stream().mapToDouble(Module::force).sum() + level(e) / 3F + Stance.shape(e).force + (Goliath.on(e) ? 2 : 0);
   }

   public static int swift(LivingEntity e) {
      return (int)working(e).stream().mapToDouble(Module::swift).sum() + Stance.shape(e).swift;
   }

   public static float guard(LivingEntity e) {
      return (float)working(e).stream().mapToDouble(Module::guard).sum() + level(e) / 2F + Stance.shape(e).guard + (Goliath.on(e) ? 3 : 0);
   }

   /** How often this suit was upgraded; nothing while it has no power. */
   private static int level(LivingEntity e) {
      return SuitHelper.powered(e) ? SuitHelper.socket(e).getOrDefault(LEVEL.get(), 0) : 0;
   }

   /** One kit for the first level, two for the second, and so on. */
   static boolean upgrade(ServerPlayer p, ItemStack held) {
      ItemStack chest = SuitHelper.socket(p);
      if (SuitHelper.active(p) == null || chest.isEmpty()) {
         PowerSystem.message(p, "Put on a suit first");
         return false;
      }
      int next = chest.getOrDefault(LEVEL.get(), 0) + 1;
      if (next > TOP) {
         PowerSystem.message(p, "This suit is already at its best");
         return false;
      }
      if (held.getCount() < next && !p.getAbilities().instabuild) {
         PowerSystem.message(p, "Level " + next + " takes " + next + " kits in one hand");
         return false;
      }
      held.consume(next, p);
      chest.set(LEVEL.get(), next);
      p.serverLevel().sendParticles(net.minecraft.core.particles.ParticleTypes.ELECTRIC_SPARK, p.getX(), p.getY() + 1, p.getZ(), 50, 0.4, 0.8, 0.4, 0.15);
      PowerSystem.sound(p, net.minecraft.sounds.SoundEvents.SMITHING_TABLE_USE, 1, 1.1F);
      PowerSystem.message(p, "Suit level " + next + " of " + TOP + ": tougher plates, harder hits");
      return true;
   }

   static boolean fit(ServerPlayer p, ItemStack held, Module m) {
      ItemStack chest = SuitHelper.socket(p);
      Suit suit = SuitHelper.active(p);
      if (suit == null || chest.isEmpty()) {
         PowerSystem.message(p, "Put on a suit first");
         return false;
      }
      List<String> now = new ArrayList<>(chest.getOrDefault(MODULES.get(), List.<String>of()));
      if (m.id.equals("autopilot_module") && !suit.nano()) {
         PowerSystem.message(p, "Only a nano suit can use the Autopilot Module");
         return false;
      }
      now.remove("remote_module");                       // an old one only takes up a slot
      if (m.id.equals("remote_module")) {
         PowerSystem.message(p, "No module needed any more. Step out of the suit and press the remote key");
         return false;
      }
      if (now.contains(m.id) && !m.id.endsWith("_disc")) {
         PowerSystem.message(p, m.name + " is already fitted");
         return false;
      }
      if (now.size() + chest.getOrDefault(dev.skyforge.ai.forge.Forge.FITTED.get(), List.<String>of()).stream().filter(dev.skyforge.ai.forge.Forge.mechanics()::containsKey).count() >= SLOTS) {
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
