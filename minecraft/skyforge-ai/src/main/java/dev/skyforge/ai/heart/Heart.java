package dev.skyforge.ai.heart;

import dev.skyforge.deploy.NovaSeedItem;
import dev.skyforge.power.CoreItem;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.item.ItemStack;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.entity.player.PlayerInteractEvent;
import net.neoforged.neoforge.network.event.RegisterPayloadHandlersEvent;
import top.theillusivec4.curios.api.CuriosApi;

/** The heart slot (a Curios slot): whatever core sits in it calls your suit. */
public final class Heart {
   public static final String SLOT = "heart";

   private Heart() {
   }

   public static void register(IEventBus bus) {
      bus.addListener((RegisterPayloadHandlersEvent e) -> e.registrar("1").playToServer(HeartKey.TYPE, HeartKey.CODEC, (key, ctx) -> {
         if (ctx.player() instanceof ServerPlayer p) {
            if (key.call()) {
               Calls.call(p);
            } else {
               Calls.takeOff(p);
            }
         }
      }));
      NeoForge.EVENT_BUS.addListener(Heart::use);
      Calls.listen();
   }

   public static ItemStack get(LivingEntity e) {
      return CuriosApi.getCuriosInventory(e).flatMap(c -> c.getStacksHandler(SLOT)).filter(h -> h.getSlots() > 0).map(h -> h.getStacks().getStackInSlot(0)).orElse(ItemStack.EMPTY);
   }

   /** False when there is no such slot, so nothing is ever lost to it. */
   public static boolean set(LivingEntity e, ItemStack stack) {
      return CuriosApi.getCuriosInventory(e).flatMap(c -> c.getStacksHandler(SLOT)).filter(h -> h.getSlots() > 0).map(h -> {
         h.getStacks().setStackInSlot(0, stack);
         return true;
      }).orElse(false);
   }

   /** Using a core with no suit on puts it in the heart slot. */
   private static void use(PlayerInteractEvent.RightClickItem e) {
      var p = e.getEntity();
      ItemStack held = e.getItemStack();
      // using a Guard Core sends out a guard, so that one needs a sneak
      boolean guard = held.is(dev.skyforge.ai.gear.Gear.GUARD_CORE.get());
      if (!(held.getItem() instanceof CoreItem || held.getItem() instanceof NovaSeedItem || guard) || p.isShiftKeyDown() != guard || SuitHelper.active(p) != null || !get(p).isEmpty()) {
         return;
      }
      if (p instanceof ServerPlayer sp) {
         if (!set(p, held.copyWithCount(1))) {
            return;
         }
         held.consume(1, p);
         PowerSystem.sound(sp, ModContent.CORE_INSERT.get(), 0.8F, 1.3F);
         PowerSystem.message(sp, "Core in your heart slot - press X to call your suit");
      }
      e.setCancellationResult(InteractionResult.sidedSuccess(p.level().isClientSide));
      e.setCanceled(true);
   }

   /** A folded nano suit goes home to the heart. */
   public static void home(ServerPlayer p) {
      ItemStack chest = p.getItemBySlot(EquipmentSlot.CHEST);
      if (chest.getItem() instanceof NovaSeedItem && get(p).isEmpty() && set(p, chest.copy())) {
         p.setItemSlot(EquipmentSlot.CHEST, ItemStack.EMPTY);
      }
   }

   /** Suits up from a nano reactor in the heart. */
   static void nano(ServerPlayer p) {
      ItemStack seed = get(p).copy(), old = p.getItemBySlot(EquipmentSlot.CHEST);
      set(p, ItemStack.EMPTY);
      p.setItemSlot(EquipmentSlot.CHEST, seed);
      if (NovaSeedItem.toggle(p)) {
         if (!old.isEmpty() && !p.getInventory().add(old)) {
            p.drop(old, false);
         }
      } else {
         p.setItemSlot(EquipmentSlot.CHEST, old);
         set(p, seed);
      }
   }
}
