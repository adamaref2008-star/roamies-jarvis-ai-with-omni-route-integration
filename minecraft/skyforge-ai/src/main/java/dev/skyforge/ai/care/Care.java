package dev.skyforge.ai.care;

import com.google.gson.JsonObject;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.power.SuitData;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitArmorItem;
import dev.skyforge.suit.SuitHelper;
import java.util.Map;
import java.util.WeakHashMap;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.SoundType;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.ModContainer;
import net.neoforged.fml.config.ModConfig;
import net.neoforged.neoforge.common.ModConfigSpec;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.entity.living.LivingDamageEvent;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;
import net.neoforged.neoforge.registries.DeferredBlock;
import net.neoforged.neoforge.registries.DeferredItem;
import net.neoforged.neoforge.registries.DeferredRegister;

/** What damage does to a suit and how it is put right. The server's half; motion/Hurt.java is what you see of it. */
public final class Care {
   /** How worn a piece is when it starts to show, spark, and fail. */
   public static final float SPARKS = 0.45F, FAILING = 0.75F;
   private static final int REST = 200;
   private static final DeferredRegister.Blocks BLOCKS = DeferredRegister.createBlocks("skyforge");
   private static final DeferredRegister.Items ITEMS = DeferredRegister.createItems("skyforge");
   public static final DeferredBlock<RepairBay> BAY = BLOCKS.register("repair_bay", () -> new RepairBay(
      BlockBehaviour.Properties.of().strength(3.5F).requiresCorrectToolForDrops().sound(SoundType.METAL).noOcclusion().lightLevel(s -> s.getValue(RepairBay.IRON) > 0 ? 9 : 3)));
   private static final DeferredRegister<net.minecraft.world.level.block.entity.BlockEntityType<?>> KINDS = DeferredRegister.create(net.minecraft.core.registries.Registries.BLOCK_ENTITY_TYPE, "skyforge");
   public static final java.util.function.Supplier<net.minecraft.world.level.block.entity.BlockEntityType<RepairBay.Bay>> BAY_ENTITY = KINDS.register("repair_bay",
      () -> net.minecraft.world.level.block.entity.BlockEntityType.Builder.of(RepairBay.Bay::new, BAY.get()).build(null));
   public static final DeferredItem<BlockItem> BAY_ITEM = ITEMS.registerSimpleBlockItem(BAY);
   private static final ModConfigSpec SPEC;
   private static final ModConfigSpec.BooleanValue FIELD, FAULTS;
   private static final ModConfigSpec.DoubleValue FIELD_COST, PLATE_COST, FRAME_COST;
   private static final Map<ServerPlayer, Integer> PLATED = new WeakHashMap<>();
   private static final int PLATE = 200, AGAIN = 1200;
   private static final Map<ServerPlayer, Integer> HIT = new WeakHashMap<>();

   static {
      ModConfigSpec.Builder b = new ModConfigSpec.Builder();
      FIELD = b.comment("Suits patch themselves up to half with core energy, while you stand still-ish on the ground out of a fight.").define("fieldRepair", true);
      FIELD_COST = b.comment("Core energy for each percent of a piece that field repair mends.").defineInRange("fieldRepairEnergy", 30.0, 0, 1000);
      FAULTS = b.comment("Badly damaged boots now and then cut out for half a second in flight.").define("thrusterFaults", true);
      PLATE_COST = b.comment("Core energy a nano suit spends on emergency plating when you are nearly dead (four extra hearts for ten seconds, once a minute). 0 turns it off.")
         .defineInRange("emergencyPlatingEnergy", 400.0, 0, 100000);
      FRAME_COST = b.comment("Percent of the core the Goliath Frame uses up each second, on top of what the core makes in that time.").defineInRange("goliathFrameDrain", 0.6, 0, 100);
      SPEC = b.build();
   }

   private Care() {
   }

   public static void register(IEventBus bus, ModContainer container) {
      BLOCKS.register(bus);
      ITEMS.register(bus);
      KINDS.register(bus);
      container.registerConfig(ModConfig.Type.COMMON, SPEC, "skyforge-care.toml");
      NeoForge.EVENT_BUS.addListener((PlayerTickEvent.Post e) -> {
         if (e.getEntity() instanceof ServerPlayer p && p.tickCount % 20 == 0 && p.isAlive()) {
            second(p);
         }
      });
      NeoForge.EVENT_BUS.addListener((LivingDamageEvent.Post e) -> {
         if (e.getEntity() instanceof ServerPlayer p) {
            HIT.put(p, p.server.getTickCount());
            brace(p);
         }
      });
   }

   /** 0 is new, 1 is about to break. */
   public static float wear(ItemStack s) {
      return s.getItem() instanceof SuitArmorItem && s.isDamageableItem() ? s.getDamageValue() / (float)Math.max(1, s.getMaxDamage()) : 0;
   }

   private static void second(ServerPlayer p) {
      Suit suit = SuitHelper.powered(p) ? SuitHelper.active(p) : null;
      if (suit == null || p.getAbilities().instabuild) {
         return;
      }
      SuitData d = PowerSystem.data(p);
      int cap = SuitHelper.capacity(p, suit);
      if (d.flying) {
         if (FAULTS.get() && wear(p.getItemBySlot(EquipmentSlot.FEET)) > FAILING && p.getRandom().nextInt(9) == 0) {
            fault(p);
         }
         return;
      }
      if (suit.nano() && FIELD.get() && p.server.getTickCount() - HIT.getOrDefault(p, -REST) >= REST / 2) {
         // liquid metal needs no rest: all the way to new, on the move, three parts in a hundred a second
         ItemStack s = worst(p);
         if (wear(s) > 0 && d.energy(suit, cap) > cap * 0.25F && d.spend(suit, FIELD_COST.get().floatValue() * 2, cap)) {
            s.setDamageValue(s.getDamageValue() - Math.max(1, s.getMaxDamage() * 3 / 100));
         }
         return;
      }
      if (!FIELD.get() || !p.onGround() || p.server.getTickCount() - HIT.getOrDefault(p, -REST) < REST || d.energy(suit, cap) < cap * 0.4F) {
         return;
      }
      ItemStack s = worst(p);
      if (wear(s) > 0.5F && d.spend(suit, FIELD_COST.get().floatValue(), cap)) {
         s.setDamageValue(s.getDamageValue() - Math.max(1, s.getMaxDamage() / 100));
      }
   }

   public static float frame() {
      return FRAME_COST.get().floatValue() / 100;
   }

   /** A nano suit pours itself thick over the chest when its wearer is nearly dead. */
   private static void brace(ServerPlayer p) {
      Suit suit = SuitHelper.powered(p) ? SuitHelper.active(p) : null;
      int time = p.server.getTickCount();
      float cost = PLATE_COST.get().floatValue();
      if (suit == null || !suit.nano() || cost <= 0 || !p.isAlive() || p.getHealth() > p.getMaxHealth() * 0.3F || time - PLATED.getOrDefault(p, -AGAIN) < AGAIN
         || !p.getAbilities().instabuild && !PowerSystem.data(p).spend(suit, cost, SuitHelper.capacity(p, suit))) {
         return;
      }
      PLATED.put(p, time);
      p.addEffect(new net.minecraft.world.effect.MobEffectInstance(net.minecraft.world.effect.MobEffects.ABSORPTION, PLATE, 1, false, false, true));
      JsonObject o = new JsonObject();
      o.addProperty("t", "plate");
      o.addProperty("who", p.getId());
      o.addProperty("ticks", PLATE);
      Forge.show(p, o);
      PowerSystem.sound(p, net.minecraft.sounds.SoundEvents.AMETHYST_BLOCK_RESONATE, 1, 0.6F);
      PowerSystem.message(p, "Emergency plating");
   }

   public static void fault(ServerPlayer p) {
      JsonObject o = new JsonObject();
      o.addProperty("t", "cough");
      o.addProperty("who", p.getId());
      Forge.show(p, o);
      PowerSystem.sound(p, ModContent.SPARK.get(), 0.9F, 0.7F);
      PowerSystem.sound(p, ModContent.SHUTDOWN.get(), 0.6F, 1.5F);
   }

   private static ItemStack worst(net.minecraft.world.entity.LivingEntity e) {
      ItemStack worst = ItemStack.EMPTY;
      for (EquipmentSlot slot : SuitHelper.ARMOR) {
         ItemStack s = e.getItemBySlot(slot);
         if (wear(s) > wear(worst)) {
            worst = s;
         }
      }
      return worst;
   }

   /** Mends a tenth of the worst piece. False if there is nothing to mend. */
   static boolean mend(net.minecraft.world.entity.LivingEntity e) {
      ItemStack worst = worst(e);
      if (worst.isEmpty()) {
         return false;
      }
      worst.setDamageValue(Math.max(0, worst.getDamageValue() - Math.max(1, worst.getMaxDamage() / 10)));
      return true;
   }

   public static int percent(net.minecraft.world.entity.LivingEntity e) {
      float left = 0;
      int n = 0;
      for (EquipmentSlot slot : SuitHelper.ARMOR) {
         ItemStack s = e.getItemBySlot(slot);
         if (s.getItem() instanceof SuitArmorItem) {
            left += 1 - wear(s);
            n++;
         }
      }
      return n == 0 ? 100 : (int)(left * 100 / n);
   }
}
